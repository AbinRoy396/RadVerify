"""Evaluate paired HC model disagreement as a validation-frozen abstention signal."""
import csv
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
import tensorflow as tf

from audit_phase3_hc import measurements, stats

SOURCE=Path("data/phase2")
TARGET=Path("data/phase3")


def collect(fold, models):
    with (SOURCE/"hc18.csv").open() as handle:
        rows=[row for row in csv.DictReader(handle) if row["split"]==fold]
    cases=[]
    for start in range(0,len(rows),8):
        batch=rows[start:start+8]
        images=[]
        for row in batch:
            with Image.open(SOURCE/row["image"]) as raw:
                images.append(raw.convert("L"))
        masks=[]
        for model in models:
            size=model.input_shape[1]
            inputs=np.stack([np.asarray(im.resize((size,size),Image.Resampling.BILINEAR)) for im in images])
            masks.append(model(inputs[...,None].astype(np.float32)/255,training=False).numpy()[...,0])
        for row,image,head,attention in zip(batch,images,*masks):
            candidates=[]
            for pred,threshold in ((head,.65),(attention,.5)):
                mask=cv2.resize(pred,image.size,interpolation=cv2.INTER_LINEAR)>=threshold
                candidates.append(measurements(mask,float(row["spacing_mm"])).get("least_squares"))
            if None not in candidates:
                cases.append((row["image"],float(row["hc_mm"]),candidates[0],abs(candidates[0]-candidates[1])))
    return cases,len(rows)


def main():
    models=[tf.keras.models.load_model(SOURCE/name/"best.keras",compile=False)
            for name in ("hc18_unet","hc18_attention")]
    development,total=collect("validation",models)
    cutoff=float(np.quantile([row[-1] for row in development],.90))
    accepted=lambda rows:[row[:3] for row in rows if row[-1]<=cutoff]
    report={"validation":stats(accepted(development),total),"cutoff_mm":cutoff,
            "policy":"The development 90th percentile of absolute model disagreement. Missing evidence abstains."}
    (TARGET/"hc_selective_policy.json").write_text(json.dumps(report,indent=2))
    historical,n=collect("test",models)
    report["historical"]=stats(accepted(historical),n)
    (TARGET/"hc_selective_results.json").write_text(json.dumps(report,indent=2))
    print(report,flush=True)


if __name__=="__main__":
    main()
