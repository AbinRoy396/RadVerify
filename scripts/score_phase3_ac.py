"""Score the frozen AC model in original pixels with the supplied spacing."""
import csv
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
import tensorflow as tf

from audit_phase3_hc import measurements, stats

ROOT=Path("data/phase3")


def main():
    with (ROOT/"acouslic_manifest.csv").open() as handle:
        rows=list(csv.DictReader(handle))
    seen, groups={}, {}
    for row in rows:
        fold=row["split"]
        if groups.setdefault(row["patient"],fold)!=fold:
            raise ValueError("Subject overlap")
        with Image.open(ROOT/row["image"]) as source:
            image=source.convert("L")
            digest=hashlib.sha256(str(image.size).encode()+image.tobytes()).digest()
        if seen.setdefault(digest,fold)!=fold:
            raise ValueError("Image overlap")
    model=tf.keras.models.load_model(ROOT/"acouslic_unet/best.keras",compile=False)
    size=model.input_shape[1]
    report={"subject_counts":{split:len({row["patient"] for row in rows if row["split"]==split})
                             for split in ("train","validation","test")},
            "reference":"Same-frame expert polygons converted with publisher spacing. Sweep-level AC values were not used as if measured on these frames."}
    for fold in ("validation","test"):
        subset=[row for row in rows if row["split"]==fold]
        dice,iou,calibrated=[],[],[]
        for start in range(0,len(subset),8):
            batch=subset[start:start+8]
            images=[]
            for row in batch:
                with Image.open(ROOT/row["image"]) as source:
                    images.append(source.convert("L"))
            small=np.stack([np.asarray(im.resize((size,size),Image.Resampling.BILINEAR)) for im in images])
            maps=model(small[...,None].astype(np.float32)/255,training=False).numpy()[...,0]
            for row,im,probability in zip(batch,images,maps):
                pred=cv2.resize(probability,im.size,interpolation=cv2.INTER_LINEAR)>=.5
                truth=cv2.imread(str(ROOT/row["mask"]),cv2.IMREAD_GRAYSCALE)>0
                overlap=np.count_nonzero(pred&truth)
                dice.append(2*overlap/(pred.sum()+truth.sum()))
                iou.append(overlap/np.count_nonzero(pred|truth))
                spacing=np.array([float(row["spacing_x_mm"]),float(row["spacing_y_mm"])])
                if np.isfinite(spacing).all() and (spacing>0).all():
                    ref=measurements(truth,spacing).get("least_squares")
                    guess=measurements(pred,spacing).get("least_squares")
                    if ref is not None and guess is not None:
                        calibrated.append((row["image"],ref,guess))
        report[fold]={"frames":len(subset),"dice":float(np.mean(dice)),"iou":float(np.mean(iou)),
                      "measurement":stats(calibrated,len(subset)) if calibrated else {"n":0,"coverage":0}}
    (ROOT/"acouslic_results.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    main()
