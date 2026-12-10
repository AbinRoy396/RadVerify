"""Materialize source-separated OOD and controlled quality stress cohorts."""
import csv
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageFilter


def prepare():
    root = Path("data/phase3")
    prior = Path("data/phase2")
    counts = Counter()

    def save(split, group, name, image):
        target = root/"ood"/split/group
        target.mkdir(parents=True, exist_ok=True)
        path = target/f"{name}.png"
        if isinstance(image, Image.Image):
            image.save(path)
        else:
            Image.fromarray(image).save(path)
        counts[f"{split}/{group}"] += 1

    rng = np.random.default_rng(103)
    for split, published in (("development", "train"), ("evaluation", "test")):
        for source in ("breast","pneumonia"):
            with np.load(root/f"{source}.npz") as data:
                images = data[f"{published}_images"]
                for index in rng.choice(len(images), min(150,len(images)), replace=False):
                    save(split,source,index,images[index].squeeze())
        fashion = root/f"fashion_{published}.gz"
        if fashion.is_file():
            with gzip.open(fashion,"rb") as handle:
                pixels = np.frombuffer(handle.read()[16:],np.uint8).reshape(-1,28,28)
            for index in rng.choice(len(pixels),min(150,len(pixels)),replace=False):
                save(split,"fashion",index,pixels[index])
        fold = "train" if split == "development" else "test"
        choices = sorted((prior/"core_prepared"/fold).glob("*/*.png"))
        for index in rng.choice(len(choices),150,replace=False):
            with Image.open(choices[index]) as scan:
                save(split,"severe_blur",choices[index].stem,scan.convert("L").filter(ImageFilter.GaussianBlur(14)))

    seen_patients, seen_pixels = set(), set()
    with ZipFile(prior/"FETAL_PLANES_PARALLEL.zip") as archive:
        paths = {Path(path).stem:path for path in archive.namelist() if path.startswith("Images/") and path.endswith(".png")}
        with (prior/"fetal_original_metadata.csv").open(encoding="utf-8-sig") as handle:
            rows = [{k.strip():v.strip() for k,v in r.items()}
                    for r in csv.DictReader(handle,delimiter=";")]
        rows.sort(key=lambda row:hashlib.sha256(row["Image_name"].encode()).digest())
        prior_ood = {path.stem for path in (prior/"fetal_ood"/"test").glob("*/*.png")}
        for row in rows:
            plane = row["Plane"]
            if plane == "Maternal cervix":
                group = "maternal_cervix"
            elif plane == "Fetal brain" and row["Brain_plane"] == "Other":
                group = "other_brain_plane"
            else:
                continue
            split = "development" if row["Train"] == "1" else "evaluation"
            patient = row["Patient_num"]
            if patient in seen_patients or counts[f"{split}/{group}"] >= 150 or row["Image_name"] in prior_ood:
                continue
            from io import BytesIO
            with Image.open(BytesIO(archive.read(paths[row["Image_name"]]))) as image:
                image = image.convert("RGB")
                digest = hashlib.sha256(image.tobytes()).digest()
                if digest in seen_pixels:
                    continue
                seen_pixels.add(digest)
                seen_patients.add(patient)
                save(split,group,row["Image_name"],image)
    report = {"counts":dict(sorted(counts.items())),
              "notes":"Published train/test splits for MedMNIST and Fashion-MNIST. Fetal Planes publisher patient split excludes Phase 2 OOD images by filename. Blur is a controlled stress test; its evaluation base images come from the historical in-distribution partition."}
    (root/"ood_manifest.json").write_text(json.dumps(report,indent=2))
    return report


if __name__ == "__main__":
    print(prepare())
