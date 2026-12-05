"""Validate and materialize a patient-disjoint plane dataset from a reviewed CSV."""
import argparse
import csv
import hashlib
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image


SPLITS = {"train", "validation", "test", "calibration"}


def prepare(manifest, root, output, *, exclude_cross_split_duplicates=False, required_splits=("train", "validation", "test")):
    """Require explicit patient IDs and fixed split assignments from source metadata."""
    root = root.resolve()
    groups = defaultdict(list)
    patient_split = {}
    rejected = Counter()
    with manifest.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            patient, split, label = (row[key].strip() for key in ("patient", "split", "label"))
            path = (root / row["image"]).resolve()
            if (not patient or split not in SPLITS or not label or label in {".", ".."}
                    or any(c in label for c in '/\\:') or not path.is_relative_to(root)):
                raise ValueError("Invalid patient, split, label or image path")
            if patient_split.setdefault(patient, split) != split:
                raise ValueError("Patient overlap between splits")
            try:
                with Image.open(path) as image:
                    if image.format not in {"JPEG", "PNG", "BMP"}:
                        raise ValueError("Unsupported format")
                    image = image.convert("RGB")
                    digest = hashlib.sha256(str(image.size).encode() + image.tobytes()).hexdigest()
            except (OSError, ValueError, Image.DecompressionBombError):
                rejected["corrupt_or_unsupported"] += 1
                continue
            groups[digest].append((patient, split, label, path))

    kept = []
    for digest, rows in groups.items():
        if len({row[2] for row in rows}) != 1:
            rejected["conflicting_labels"] += len(rows)
        elif len({row[1] for row in rows}) != 1:
            if not exclude_cross_split_duplicates:
                raise ValueError("Decoded-pixel duplicate spans splits")
            rejected["cross_split_duplicate"] += len(rows)
        else:
            kept.append((digest, *rows[0]))
            rejected["duplicate"] += len(rows) - 1

    counts = Counter((split, label) for _, _, split, label, _ in kept)
    labels = sorted({label for _, label in counts})
    if not labels or any(not counts[split, label] for split in required_splits for label in labels):
        raise ValueError("Every class requires decodable images in all required splits")

    output.mkdir(parents=True, exist_ok=False)
    for digest, _, split, label, path in kept:
        destination = output / split / label / (digest + path.suffix.lower())
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
    (output / "labels.json").write_text(json.dumps(labels, indent=2), encoding="utf-8")
    report = {"counts": {f"{split}/{label}": n for (split, label), n in sorted(counts.items())},
              "rejected": dict(rejected)}
    (output / "audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("manifest", "root", "output"):
        parser.add_argument(f"--{field}", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.manifest, args.root, args.output), indent=2))
