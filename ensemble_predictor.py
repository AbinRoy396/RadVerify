"""
Simple ensemble inference/evaluation for RadVerify classifiers.

Usage:
  python ensemble_predictor.py \
    --models models_v6_run1/best_model.keras models_v6_run2/best_model.keras \
    --labels models_v6_run1/labels.json \
    --image path/to/scan.jpg

  python ensemble_predictor.py \
    --models models_v6_run1/best_model.keras models_v6_run2/best_model.keras \
    --labels models_v6_run1/labels.json \
    --eval-dataset data/structure_dataset_core6_v2/test \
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


class EnsemblePredictor:
    def __init__(self, model_paths: list[str]):
        if not model_paths:
            raise ValueError("At least one model path is required.")
        self.models = [tf.keras.models.load_model(path, compile=False) for path in model_paths]

    def predict_proba(self, image: np.ndarray) -> np.ndarray:
        batch = image[np.newaxis, ...]
        probs = [model.predict(batch, verbose=0)[0] for model in self.models]
        return np.mean(np.stack(probs, axis=0), axis=0)

    def predict_label(self, image: np.ndarray) -> int:
        probs = self.predict_proba(image)
        return int(np.argmax(probs))


def evaluate_dataset(predictor: EnsemblePredictor, class_names: list[str], eval_dir: str, img_size: int):
    idx = {c: i for i, c in enumerate(class_names)}
    n = len(class_names)
    cm = np.zeros((n, n), dtype=int)
    total = 0

    for true_cls in class_names:
        cdir = Path(eval_dir) / true_cls
        if not cdir.is_dir():
            continue
        for f in cdir.iterdir():
            if not f.is_file():
                continue
            if f.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp"}:
                continue
            img = load_image(str(f), img_size)
            pred_idx = predictor.predict_label(img)
            cm[idx[true_cls], pred_idx] += 1
            total += 1

    per_class = {}
    for i, name in enumerate(class_names):
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn = cm[i, :].sum() - tp
        pr = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rc = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * pr * rc / (pr + rc) if (pr + rc) > 0 else 0.0
        per_class[name] = {
            "precision": round(pr, 4),
            "recall": round(rc, 4),
            "f1": round(f1, 4),
            "support": int(cm[i].sum()),
        }

    acc = float(np.trace(cm) / max(1, total))
    macro_f1 = float(np.mean([m["f1"] for m in per_class.values()])) if per_class else 0.0
    return {
        "class_names": class_names,
        "confusion_matrix": cm.tolist(),
        "per_class": per_class,
        "accuracy": round(acc, 4),
        "macro_f1": round(macro_f1, 4),
        "samples": total,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True, help="List of .keras/.h5 model files")
    ap.add_argument("--labels", required=True, help="Path to labels.json for class ordering")
    ap.add_argument("--image", help="Single image to classify")
    ap.add_argument("--eval-dataset", help="Class-folder dataset split to evaluate")
    ap.add_argument("--img-size", type=int, default=300)
    ap.add_argument("--out", default=None, help="Optional output JSON path")
    args = ap.parse_args()

    predictor = EnsemblePredictor(args.models)
    class_names = json.load(open(args.labels, "r", encoding="utf-8"))

    if args.image:
        img = load_image(args.image, args.img_size)
        probs = predictor.predict_proba(img)
        pred_idx = int(np.argmax(probs))
        result = {
            "label": class_names[pred_idx],
            "confidence": round(float(probs[pred_idx]), 4),
            "probabilities": {class_names[i]: round(float(p), 4) for i, p in enumerate(probs)},
        }
        print(json.dumps(result, indent=2))
    elif args.eval_dataset:
        if not os.path.isdir(args.eval_dataset):
            raise FileNotFoundError(f"Dataset directory not found: {args.eval_dataset}")
        result = evaluate_dataset(predictor, class_names, args.eval_dataset, args.img_size)
        print(
            f"Ensemble accuracy: {result['accuracy']*100:.1f}%  "
            f"macro-F1: {result['macro_f1']:.4f}  (n={result['samples']})"
        )
    else:
        raise SystemExit("Pass either --image or --eval-dataset")

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)
        print(f"Wrote result to {args.out}")


if __name__ == "__main__":
    main()
