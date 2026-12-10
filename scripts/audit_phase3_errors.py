"""Audit development errors by source device and export a review contact sheet."""
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps


def main():
    root=Path("data/phase3")
    prior=Path("data/phase2")
    with (prior/"fetal_original_metadata.csv").open() as file:
        metadata={row["Image_name"]:row for row in csv.DictReader(file,delimiter=";")}
    with (prior/"core.csv").open() as file:
        rows=[row for row in csv.DictReader(file) if row["split"]=="validation"]
    by_hash={}
    for row in rows:
        source=prior/row["image"]
        with Image.open(source) as raw:
            rgb=raw.convert("RGB")
            digest=hashlib.sha256(str(rgb.size).encode()+rgb.tobytes()).hexdigest()
        by_hash[digest]=metadata.get(source.stem,{})
    with np.load(root/"validation_errors.npz",allow_pickle=False) as errors:
        failed={Path(path).stem for path in errors["paths"]}
        features=np.load(root/"features/v2s/validation.npz",allow_pickle=False)
        counts=defaultdict(lambda:{"images":0,"errors":0})
        for path in features["paths"]:
            digest=Path(path).stem
            key=by_hash.get(digest,{}).get("US_Machine","unknown")
            counts[key]["images"]+=1
            counts[key]["errors"]+=digest in failed
        rows=[]
        for index in np.argsort(-errors["probabilities"].max(1))[:12]:
            rows.append((Path(errors["paths"][index]),errors["classes"][errors["labels"][index]],
                         errors["classes"][errors["predictions"][index]],
                         float(errors["probabilities"][index].max())))
    canvas=Image.new("RGB",(1080,252*((len(rows)+2)//3)),(20,23,27))
    draw=ImageDraw.Draw(canvas)
    for i,(path,actual,predicted,confidence) in enumerate(rows):
        with Image.open(path) as raw:
            thumb=ImageOps.contain(raw.convert("L"),(350,198))
        x,y=(i%3)*360,(i//3)*252
        canvas.paste(thumb,(x+(360-thumb.width)//2,y+2))
        draw.text((x+9,y+205),f"Label: {actual}",fill="white")
        draw.text((x+9,y+225),f"Predicted: {predicted}, {confidence:.1%}",fill="#f6ba75")
    if rows:
        canvas.save(root/"validation_review.png")
    (root/"validation_device_errors.json").write_text(json.dumps(dict(counts),indent=2))


if __name__=="__main__":
    main()
