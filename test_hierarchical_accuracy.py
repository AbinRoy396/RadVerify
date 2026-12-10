"""
Evaluate the two-stage hierarchical classifier on a flat class-folder dataset.

Usage:
  python test_hierarchical_accuracy.py \
    --coarse-model models_v6_coarse4/best_model.keras \
    --coarse-labels models_v6_coarse4/labels.json \
    --brain-model models_v6_brain3/best_model.keras \
    --brain-labels models_v6_brain3/labels.json \
    --eval-dataset data/structure_dataset_core6_v2/test
"""

from __future__ import annotations

import argparse
import json

import tensorflow as tf

from infer_hierarchical import evaluate_dataset


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--coarse-model", required=True)
    ap.add_argument("--coarse-labels", required=True)
    ap.add_argument("--brain-model", required=True)
    ap.add_argument("--brain-labels", required=True)
    ap.add_argument("--eval-dataset", required=True)
    ap.add_argument("--img-size", type=int, default=300)
    ap.add_argument("--out", default="hierarchical_eval_result.json")
    args = ap.parse_args()

    coarse_model = tf.keras.models.load_model(args.coarse_model, compile=False)
    brain_model = tf.keras.models.load_model(args.brain_model, compile=False)
    coarse_labels = json.load(open(args.coarse_labels, "r", encoding="utf-8"))
    brain_labels = json.load(open(args.brain_labels, "r", encoding="utf-8"))

    result = evaluate_dataset(
        coarse_model=coarse_model,
        coarse_labels=coarse_labels,
        brain_model=brain_model,
        brain_labels=brain_labels,
        eval_dir=args.eval_dataset,
        img_size=args.img_size,
    )

    print(
        f"Hierarchical accuracy: {result['accuracy']*100:.2f}%  "
        f"Macro-F1={result['macro_f1']:.4f}  Samples={result['samples']}"
    )
    for cls, metrics in result["per_class"].items():
        print(
            f"  {cls}: F1={metrics['f1']:.3f} "
            f"precision={metrics['precision']:.2f} recall={metrics['recall']:.2f} "
            f"support={metrics['support']}"
        )

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(f"Saved report: {args.out}")


if __name__ == "__main__":
    main()
