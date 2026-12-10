"""
Create patient-level train/validation/test splits from a flat image dataset.

This script:
1. Extracts patient/study IDs from filenames (assumes format like: patientID_studyID_viewID.png)
2. Splits by patient (not image) to prevent data leakage
3. Maintains class balance across splits
4. Outputs reorganized dataset structure

Usage:
  python scripts/create_patient_splits.py \
    --source data/structure_dataset_core6_v1 \
    --output data/structure_dataset_core6_v1_patient_split \
    --train-ratio 0.7 --val-ratio 0.15 --test-ratio 0.15
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
from collections import defaultdict
from pathlib import Path


def parse_patient_study_id(filename: str) -> tuple[str, str]:
    """
    Parse patient and study ID from filename.
    
    Expected formats:
    - patientID_studyID_viewID.ext
    - patientID_studyID.ext  
    - studyID_viewID.ext (if no patient ID)
    
    Returns (patient_id, study_id)
    """
    stem = Path(filename).stem
    parts = stem.split('_')
    
    if len(parts) >= 3:
        # patientID_studyID_viewID
        return parts[0], f"{parts[0]}_{parts[1]}"
    elif len(parts) == 2:
        # patientID_studyID or studyID_viewID
        return parts[0], stem
    else:
        # Use full filename as fallback
        return stem, stem


def create_patient_splits(
    source_dir: Path,
    output_dir: Path,
    classes: list[str],
    train_ratio: float = 0.7,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42,
    min_images_per_patient: int = 1,
):
    """Create patient-level splits."""
    random.seed(seed)
    
    # Gather all images grouped by patient
    patient_images: dict[str, list[tuple[Path, str]]] = defaultdict(list)
    
    for cls in classes:
        cls_dir = source_dir / cls
        if not cls_dir.exists():
            continue
        for img_path in cls_dir.iterdir():
            if not img_path.is_file():
                continue
            patient_id, study_id = parse_patient_study_id(img_path.name)
            patient_images[patient_id].append((img_path, cls))
    
    print(f"Found {len(patient_images)} unique patients")
    
    # Group patients by their class distribution for stratified splitting
    patient_class_map = {}
    for patient_id, images in patient_images.items():
        if len(images) < min_images_per_patient:
            continue
        # Assign patient to their most frequent class
        class_counts = defaultdict(int)
        for _, cls in images:
            class_counts[cls] += 1
        dominant_class = max(class_counts.items(), key=lambda x: x[1])[0]
        patient_class_map[patient_id] = dominant_class
    
    # Stratified split by class
    class_to_patients = defaultdict(list)
    for patient_id, cls in patient_class_map.items():
        class_to_patients[cls].append(patient_id)
    
    train_patients = set()
    val_patients = set()
    test_patients = set()
    
    for cls, patients in class_to_patients.items():
        random.shuffle(patients)
        n = len(patients)
        n_train = int(n * train_ratio)
        n_val = int(n * val_ratio)
        
        train_patients.update(patients[:n_train])
        val_patients.update(patients[n_train:n_train + n_val])
        test_patients.update(patients[n_train + n_val:])
        
        print(f"  {cls}: {len(patients)} patients -> train={n_train}, val={n_val}, test={n - n_train - n_val}")
    
    # Create output structure
    splits = {"train": train_patients, "validation": val_patients, "test": test_patients}
    
    output_counts = defaultdict(lambda: defaultdict(int))
    
    for split_name, patient_set in splits.items():
        for patient_id in patient_set:
            for img_path, cls in patient_images[patient_id]:
                dst_dir = output_dir / split_name / cls
                dst_dir.mkdir(parents=True, exist_ok=True)
                dst_path = dst_dir / img_path.name
                shutil.copy2(img_path, dst_path)
                output_counts[split_name][cls] += 1
    
    # Summary
    total = {split: sum(c.values()) for split, c in output_counts.items()}
    summary = {
        "source": str(source_dir),
        "output": str(output_dir),
        "classes": classes,
        "split_ratios": {"train": train_ratio, "validation": val_ratio, "test": test_ratio},
        "patients_per_split": {k: len(v) for k, v in splits.items()},
        "images_per_split": dict(output_counts),
        "totals": total,
        "seed": seed,
    }
    
    summary_path = output_dir / "patient_split_summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    with summary_path.open("w") as f:
        json.dump(summary, f, indent=2)
    
    print(f"\nSplit summary:")
    print(f"  Train: {total['train']} images ({len(train_patients)} patients)")
    print(f"  Val:   {total['validation']} images ({len(val_patients)} patients)")
    print(f"  Test:  {total['test']} images ({len(test_patients)} patients)")
    print(f"  Summary: {summary_path}")
    
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, help="Source dataset directory (flat class folders)")
    parser.add_argument("--output", required=True, help="Output dataset directory (split/class structure)")
    parser.add_argument("--labels", default="models/labels.json", help="Path to labels.json")
    parser.add_argument("--train-ratio", type=float, default=0.7)
    parser.add_argument("--val-ratio", type=float, default=0.15)
    parser.add_argument("--test-ratio", type=float, default=0.15)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    
    if abs(args.train_ratio + args.val_ratio + args.test_ratio - 1.0) > 1e-6:
        raise ValueError("Ratios must sum to 1.0")
    
    # Load class names
    with open(args.labels) as f:
        classes = json.load(f)
    
    source = Path(args.source)
    output = Path(args.output)
    
    # If source is already split, flatten first
    if (source / "train").exists() and (source / "validation").exists():
        # Flatten existing splits
        flat_dir = output.parent / (output.name + "_flat")
        flat_dir.mkdir(parents=True, exist_ok=True)
        for split in ["train", "validation", "test"]:
            for cls in classes:
                src_dir = source / split / cls
                if not src_dir.exists():
                    continue
                dst_dir = flat_dir / cls
                dst_dir.mkdir(parents=True, exist_ok=True)
                for f in src_dir.iterdir():
                    if f.is_file():
                        shutil.copy2(f, dst_dir / f.name)
        source = flat_dir
    
    create_patient_splits(
        source, output, classes,
        train_ratio=args.train_ratio,
        val_ratio=args.val_ratio,
        test_ratio=args.test_ratio,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()