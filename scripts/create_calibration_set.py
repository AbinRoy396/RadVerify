"""
Create held-out calibration set for threshold calibration.

This script:
1. Splits a portion of training data as calibration set (separate from validation)
2. Ensures patient-level separation between train/cal/val/test
3. Used for calibrating per-class thresholds without leaking into validation metrics

Usage:
  python scripts/create_calibration_set.py \
    --dataset data/structure_dataset_core6_v1_patient_split \
    --cal-ratio 0.1 \
    --output data/structure_dataset_core6_v1_with_cal
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
from collections import defaultdict
from pathlib import Path


def parse_patient_study_id(filename: str) -> tuple[str, str]:
    """Parse patient and study ID from filename."""
    stem = Path(filename).stem
    parts = stem.split('_')
    
    if len(parts) >= 3:
        return parts[0], f"{parts[0]}_{parts[1]}"
    elif len(parts) == 2:
        return parts[0], stem
    else:
        return stem, stem


def create_calibration_split(
    source_dir: Path,
    output_dir: Path,
    classes: list[str],
    cal_ratio: float = 0.1,
    seed: int = 42,
):
    """Extract calibration set from training data at patient level."""
    random.seed(seed)
    
    # Load existing splits
    train_dir = source_dir / "train"
    val_dir = source_dir / "validation"
    test_dir = source_dir / "test"
    
    if not train_dir.exists():
        raise ValueError(f"Train directory not found: {train_dir}")
    
    # Gather training images by patient
    train_patients: dict[str, list[tuple[Path, str]]] = defaultdict(list)
    
    for cls in classes:
        cls_dir = train_dir / cls
        if not cls_dir.exists():
            continue
        for img_path in cls_dir.iterdir():
            if not img_path.is_file():
                continue
            patient_id, _ = parse_patient_study_id(img_path.name)
            train_patients[patient_id].append((img_path, cls))
    
    print(f"Training patients: {len(train_patients)}")
    
    # Group patients by dominant class for stratified sampling
    patient_class_map = {}
    for patient_id, images in train_patients.items():
        class_counts = defaultdict(int)
        for _, cls in images:
            class_counts[cls] += 1
        dominant_class = max(class_counts.items(), key=lambda x: x[1])[0]
        patient_class_map[patient_id] = dominant_class
    
    class_to_patients = defaultdict(list)
    for patient_id, cls in patient_class_map.items():
        class_to_patients[cls].append(patient_id)
    
    # Sample calibration patients from each class
    cal_patients = set()
    remaining_train_patients = set()
    
    for cls, patients in class_to_patients.items():
        random.shuffle(patients)
        n_cal = max(1, int(len(patients) * cal_ratio))
        cal_patients.update(patients[:n_cal])
        remaining_train_patients.update(patients[n_cal:])
        print(f"  {cls}: {len(patients)} patients -> cal={n_cal}, train={len(patients) - n_cal}")
    
    # Create output structure
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Copy validation and test as-is
    for split_name in ["validation", "test"]:
        src_split = source_dir / split_name
        dst_split = output_dir / split_name
        if src_split.exists():
            shutil.copytree(src_split, dst_split, dirs_exist_ok=True)
    
    # Create new train and calibration splits
    for split_name, patient_set in [("train", remaining_train_patients), ("calibration", cal_patients)]:
        for patient_id in patient_set:
            for img_path, cls in train_patients[patient_id]:
                dst_dir = output_dir / split_name / cls
                dst_dir.mkdir(parents=True, exist_ok=True)
                dst_path = dst_dir / img_path.name
                shutil.copy2(img_path, dst_path)
    
    # Count results
    counts = {}
    for split in ["train", "calibration", "validation", "test"]:
        counts[split] = defaultdict(int)
        split_dir = output_dir / split
        if split_dir.exists():
            for cls in classes:
                cls_dir = split_dir / cls
                if cls_dir.exists():
                    counts[split][cls] = len(list(cls_dir.iterdir()))
    
    total = {split: sum(c.values()) for split, c in counts.items()}
    
    summary = {
        "source": str(source_dir),
        "output": str(output_dir),
        "classes": classes,
        "cal_ratio": cal_ratio,
        "patients": {
            "train": len(remaining_train_patients),
            "calibration": len(cal_patients),
            "validation": "preserved",
            "test": "preserved",
        },
        "images_per_split": {k: dict(v) for k, v in counts.items()},
        "totals": total,
        "seed": seed,
    }
    
    summary_path = output_dir / "calibration_split_summary.json"
    with summary_path.open("w") as f:
        json.dump(summary, f, indent=2)
    
    print(f"\nCalibration split created:")
    for split, tot in total.items():
        print(f"  {split}: {tot} images")
    print(f"  Summary: {summary_path}")
    
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, help="Source dataset with train/val/test splits")
    parser.add_argument("--output", required=True, help="Output dataset with train/cal/val/test splits")
    parser.add_argument("--labels", default="models/labels.json", help="Path to labels.json")
    parser.add_argument("--cal-ratio", type=float, default=0.1, help="Fraction of train patients for calibration")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    
    with open(args.labels) as f:
        classes = json.load(f)
    
    source = Path(args.source)
    output = Path(args.output)
    
    create_calibration_split(
        source, output, classes,
        cal_ratio=args.cal_ratio,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()