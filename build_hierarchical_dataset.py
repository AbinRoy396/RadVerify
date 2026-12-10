"""
Build the two datasets needed for the hierarchical classifier from your
existing flat 6-class core6 dataset.

Rationale: the confusion matrix shows the 3 brain sub-planes
(brain_skull, brain_cerebellum, brain_ventricles) confusing each other
heavily, while biometry_femur and heart_four_chamber_view are easy. A
single flat 6-way softmax has to discriminate skull-vs-heart and
skull-vs-ventricles with the same shared features at once. Splitting
into two stages lets each classifier specialize:

  Stage 1 (coarse, 4 classes): brain / biometry_abdomen /
           biometry_femur / heart_four_chamber_view
  Stage 2 (fine, 3 classes):   brain_skull / brain_cerebellum /
           brain_ventricles  (only ever runs on images stage 1 called
           "brain")

Usage:
  python build_hierarchical_dataset.py \\
    --source data/structure_dataset_core6_v2 \\
    --coarse-output data/structure_dataset_coarse4 \\
    --brain-output data/structure_dataset_brain3

Images are copied (not moved) so your original core6 dataset is untouched.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

BRAIN_CLASSES = ["brain_skull", "brain_cerebellum", "brain_ventricles"]
COARSE_NON_BRAIN = ["biometry_abdomen", "biometry_femur", "heart_four_chamber_view"]
SPLITS = ["train", "validation", "test"]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--source", default="data/structure_dataset_core6_v2")
    p.add_argument("--coarse-output", default="data/structure_dataset_coarse4")
    p.add_argument("--brain-output", default="data/structure_dataset_brain3")
    p.add_argument("--summary", default="logs/hierarchical_dataset_summary.json")
    return p.parse_args()


def copy_class(src_dir: Path, dst_dir: Path) -> int:
    if not src_dir.exists():
        return 0
    dst_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    for f in src_dir.iterdir():
        if f.is_file():
            shutil.copy2(f, dst_dir / f.name)
            n += 1
    return n


def main() -> int:
    args = parse_args()
    src = Path(args.source)
    coarse_out = Path(args.coarse_output)
    brain_out = Path(args.brain_output)
    summary_path = Path(args.summary)
    summary_path.parent.mkdir(parents=True, exist_ok=True)

    if not src.exists():
        raise FileNotFoundError(f"Source dataset not found: {src}")

    for out in (coarse_out, brain_out):
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True, exist_ok=True)

    counts = {"coarse": {}, "brain": {}}

    for split in SPLITS:
        counts["coarse"][split] = {}
        counts["brain"][split] = {}

        # Coarse: brain classes get merged into a single "brain" folder.
        brain_dst = coarse_out / split / "brain"
        merged = 0
        for cls in BRAIN_CLASSES:
            merged += copy_class(src / split / cls, brain_dst)
        counts["coarse"][split]["brain"] = merged

        for cls in COARSE_NON_BRAIN:
            n = copy_class(src / split / cls, coarse_out / split / cls)
            counts["coarse"][split][cls] = n

        # Brain-only: keep the 3 sub-planes as-is, no other classes.
        for cls in BRAIN_CLASSES:
            n = copy_class(src / split / cls, brain_out / split / cls)
            counts["brain"][split][cls] = n

    summary = {
        "source": str(src),
        "coarse_output": str(coarse_out),
        "brain_output": str(brain_out),
        "coarse_classes": ["brain"] + COARSE_NON_BRAIN,
        "brain_classes": BRAIN_CLASSES,
        "counts": counts,
    }
    with summary_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"Coarse dataset -> {coarse_out}")
    for split in SPLITS:
        print(f"  {split}: {counts['coarse'][split]}")
    print(f"\nBrain-only dataset -> {brain_out}")
    for split in SPLITS:
        print(f"  {split}: {counts['brain'][split]}")
    print(f"\nSummary written to {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
