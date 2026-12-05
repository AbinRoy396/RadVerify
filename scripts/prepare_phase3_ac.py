"""Acquire a subject-grouped slice of the official ACOUSLIC-AI COCO derivative."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np

ROOT=Path("data/phase3")
BASE="https://huggingface.co/datasets/dawahealth/acouslic-coco-ultrasam/resolve/dc66ef8/data/images"


def prepare():
    data=json.loads((ROOT/"acouslic_coco.json").read_text(encoding="utf-8"))
    images={item["id"]:item for item in data["images"]}
    subjects={}
    for annotation in sorted(data["annotations"],key=lambda item:hashlib.sha256(str(item["id"]).encode()).digest()):
        image=images[annotation["image_id"]]
        subject=image.get("subject_id")
        if annotation["category_id"]!=1 or subject is None or image.get("ref_ac_mm") is None:
            continue
        members=subjects.setdefault(subject,[])
        if len(members)<2:
            members.append((image,annotation))
    target=ROOT/"acouslic_frames"
    target.mkdir(exist_ok=True)
    def stage(job):
        subject,split,image,annotation=job
        file=Path(image["file_name"]).name
        path=target/file
        if not path.exists():
            subprocess.run(["curl.exe","-fsSL","--retry","2","--max-time","45","-o",str(path),f"{BASE}/{file}"],
                           check=True,capture_output=True)
        pixels=cv2.imread(str(path),cv2.IMREAD_GRAYSCALE)
        if pixels is None or pixels.shape!=(image["height"],image["width"]):
            raise ValueError("Frame dimensions differ from COCO metadata")
        mask=np.zeros(pixels.shape,np.uint8)
        points=[np.rint(np.array(shape).reshape(-1,2)).astype(np.int32) for shape in annotation["segmentation"]]
        cv2.fillPoly(mask,points,color=255)
        mask_path=target/(path.stem+"_mask.png")
        cv2.imwrite(str(mask_path),mask)
        return (subject,split,path.relative_to(ROOT).as_posix(),mask_path.relative_to(ROOT).as_posix(),
                *image["pixel_spacing_mm"],image["ref_ac_mm"])
    order=sorted(subjects,key=lambda subject:hashlib.sha256(f"phase3-ac/{subject}".encode()).digest())[:105]
    total=len(order)
    jobs=[]
    for idx,subject in enumerate(order):
        split="train" if idx<.7*total else "validation" if idx<.85*total else "test"
        for image,annotation in subjects[subject]:
            jobs.append((subject,split,image,annotation))
    with ThreadPoolExecutor(max_workers=12) as pool:
        rows=list(pool.map(stage,jobs))
    columns=("patient","split","image","mask","spacing_x_mm","spacing_y_mm","sweep_ac_mm")
    with (ROOT/"acouslic_manifest.csv").open("w",newline="") as handle:
        writer=csv.writer(handle)
        writer.writerow(columns)
        writer.writerows(rows)
    print(dict(Counter(row[1] for row in rows)),flush=True)


if __name__=="__main__":
    prepare()
