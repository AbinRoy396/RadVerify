"""
Two-stage inference: run the coarse (4-class) model first; if it says
"brain", run the brain-only (3-class) model to get the final sub-plane.
Produces the same flat 6-class label your existing verification_engine.py
and app already expect, so you don't have to change the rest of the
pipeline - only how the label gets produced.

Usage:
  python infer_hierarchical.py \\
    --coarse-model models_v6_coarse4/best_model.keras \\
    --coarse-labels models_v6_coarse4/labels.json \\
    --brain-model models_v6_brain3/best_model.keras \\
    --brain-labels models_v6_brain3/labels.json \\
    --image path/to/scan.jpg

Or evaluate a whole test split and produce a flat 6-class confusion
matrix / accuracy comparable to your existing validation_metrics.json:

  python infer_hierarchical.py \\
    --coarse-model models_v6_coarse4/best_model.keras \\
    --coarse-labels models_v6_coarse4/labels.json \\
    --brain-model models_v6_brain3/best_model.keras \\
    --brain-labels models_v6_brain3/labels.json \\
    --eval-dataset data/structure_dataset_core6_v2/test \\
    --img-size 300
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import tensorflow as tf


def load_image(path: str, img_size: int) -> np.ndarray:
    img = tf.io.read_file(path)
    img = tf.image.decode_image(img, channels=3, expand_animations=False)
    img = tf.image.resize(img, [img_size, img_size])
    img = tf.cast(img, tf.float32) / 255.0
    return img.numpy()


def predict_one(coarse_model, coarse_labels, brain_model, brain_labels,
                 img: np.ndarray, brain_coarse_name: str = "brain"):
    batch = img[np.newaxis, ...]
    coarse_probs = coarse_model.predict(batch, verbose=0)[0]
    coarse_idx = int(np.argmax(coarse_probs))
    coarse_label = coarse_labels[coarse_idx]
    coarse_conf = float(coarse_probs[coarse_idx])

    if coarse_label == brain_coarse_name:
        brain_probs = brain_model.predict(batch, verbose=0)[0]
        brain_idx = int(np.argmax(brain_probs))
        final_label = brain_labels[brain_idx]
        final_conf = float(brain_probs[brain_idx]) * coarse_conf
        stage2_probs = {brain_labels[i]: round(float(p), 4) for i, p in enumerate(brain_probs)}
    else:
        final_label = coarse_label
        final_conf = coarse_conf
        stage2_probs = None

    return {
        "final_label": final_label,
        "final_confidence": round(final_conf, 4),
        "stage1_label": coarse_label,
        "stage1_confidence": round(coarse_conf, 4),
        "stage2_probs": stage2_probs,
    }


def evaluate_dataset(coarse_model, coarse_labels, brain_model, brain_labels,
                      eval_dir: str, img_size: int):
    """Walk a flat 6-class directory (class-named subfolders) and produce a
    6-class confusion matrix / accuracy for the combined two-stage system,
    directly comparable to validation_metrics.json from the flat trainer."""
    brain_set = set(brain_labels)
    class_names = sorted([d for d in os.listdir(eval_dir)
                           if os.path.isdir(os.path.join(eval_dir, d))])
    idx = {c: i for i, c in enumerate(class_names)}
    n = len(class_names)
    cm = np.zeros((n, n), dtype=int)

    total = 0
    for true_cls in class_names:
        cdir = Path(eval_dir) / true_cls
        for f in cdir.iterdir():
            if not f.is_file():
                continue
            img = load_image(str(f), img_size)
            result = predict_one(coarse_model, coarse_labels, brain_model,
                                  brain_labels, img)
            pred_cls = result["final_label"]
            if pred_cls not in idx:
                continue
            cm[idx[true_cls], idx[pred_cls]] += 1
            total += 1

    per_class = {}
    for i, name in enumerate(class_names):
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn = cm[i, :].sum() - tp
        pr = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rc = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * pr * rc / (pr + rc) if (pr + rc) > 0 else 0.0
        per_class[name] = {"precision": round(pr, 4), "recall": round(rc, 4),
                            "f1": round(f1, 4), "support": int(cm[i].sum())}

    acc = float(np.trace(cm) / max(1, total))
    macro_f1 = float(np.mean([m["f1"] for m in per_class.values()])) if per_class else 0.0
    return {"class_names": class_names, "confusion_matrix": cm.tolist(),
            "per_class": per_class, "accuracy": round(acc, 4),
            "macro_f1": round(macro_f1, 4), "samples": total}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--coarse-model", required=True)
    ap.add_argument("--coarse-labels", required=True)
    ap.add_argument("--brain-model", required=True)
    ap.add_argument("--brain-labels", required=True)
    ap.add_argument("--image", help="Single image to classify")
    ap.add_argument("--eval-dataset", help="Flat 6-class directory to evaluate")
    ap.add_argument("--img-size", type=int, default=300)
    ap.add_argument("--out", default=None, help="Optional path to write JSON result")
    args = ap.parse_args()

    coarse_model = tf.keras.models.load_model(args.coarse_model, compile=False)
    brain_model = tf.keras.models.load_model(args.brain_model, compile=False)
    coarse_labels = json.load(open(args.coarse_labels))
    brain_labels = json.load(open(args.brain_labels))

    if args.image:
        img = load_image(args.image, args.img_size)
        result = predict_one(coarse_model, coarse_labels, brain_model, brain_labels, img)
        print(json.dumps(result, indent=2))
        if args.out:
            json.dump(result, open(args.out, "w"), indent=2)
    elif args.eval_dataset:
        result = evaluate_dataset(coarse_model, coarse_labels, brain_model,
                                   brain_labels, args.eval_dataset, args.img_size)
        print(f"Combined hierarchical accuracy: {result['accuracy']*100:.1f}%  "
              f"macro-F1: {result['macro_f1']:.4f}  (n={result['samples']})")
        for cls, m in result["per_class"].items():
            print(f"  {cls}: F1={m['f1']:.3f} precision={m['precision']:.2f} "
                  f"recall={m['recall']:.2f} support={m['support']}")
        out_path = args.out or "hierarchical_eval_result.json"
        json.dump(result, open(out_path, "w"), indent=2)
        print(f"\nFull result written to {out_path}")
    else:
        raise SystemExit("Pass either --image or --eval-dataset")


if __name__ == "__main__":
    main()
