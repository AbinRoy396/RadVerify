"""Prepare filled HC18 masks with examination-disjoint research splits."""
import argparse
from collections import Counter
import csv
import hashlib
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np


def prepare(root):
    masks = root / "hc18_masks"
    masks.mkdir(exist_ok=True)
    counts = Counter()
    content_groups = {}
    with (root / "training_set_pixel_size_and_HC.csv").open(newline="") as metadata, \
            (root / "hc18.csv").open("w", newline="") as manifest, ZipFile(root / "training_set.zip") as archive:
        writer = csv.writer(manifest)
        writer.writerow(("exam", "split", "image", "mask", "spacing_mm", "hc_mm"))
        groups = {}
        for entry in csv.DictReader(metadata):
            name = entry["filename"]
            exam = name.split("_", 1)[0]
            image_name = f"training_set/{name}"
            annotation = f"training_set/{Path(name).stem}_Annotation.png"
            try:
                image = archive.read(image_name)
                contour = cv2.imdecode(np.frombuffer(archive.read(annotation), np.uint8), cv2.IMREAD_GRAYSCALE)
                pixels = cv2.imdecode(np.frombuffer(image, np.uint8), cv2.IMREAD_GRAYSCALE)
            except KeyError:
                counts["missing"] += 1
                continue
            if contour is None or pixels is None or contour.shape != pixels.shape:
                counts["invalid"] += 1
                continue
            contours, _ = cv2.findContours((contour > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if len(contours) != 1 or cv2.contourArea(contours[0]) <= np.count_nonzero(contour):
                counts["invalid_outline"] += 1
                continue
            digest = hashlib.sha256(pixels.tobytes()).digest()
            if digest in content_groups:
                counts["duplicate"] += 1
                continue
            content_groups[digest] = exam
            bucket = hashlib.sha256(exam.encode()).digest()[0]
            split = groups.setdefault(exam, "test" if bucket < 39 else "validation" if bucket < 78 else "train")
            mask = np.zeros_like(contour)
            cv2.drawContours(mask, contours, 0, 255, cv2.FILLED)
            (root / image_name).parent.mkdir(exist_ok=True)
            (root / image_name).write_bytes(image)
            cv2.imwrite(str(masks / name), mask)
            writer.writerow((exam, split, image_name, f"hc18_masks/{name}", entry["pixel size"],
                             entry["head circumference (mm)"]))
            counts[split] += 1
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(dict(prepare(parser.parse_args().root)))
