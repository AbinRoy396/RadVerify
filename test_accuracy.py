"""
Evaluate a trained flat classifier on a class-folder test split.

Usage:
  python test_accuracy.py \
    --model models_v6/best_model.keras \
    --test-data data/structure_dataset_core6_v2/test \
    --img-size 300 \
    --out models_v6/test_accuracy_report.json
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import tensorflow as tf
from sklearn.metrics import classification_report, confusion_matrix
from tensorflow.keras.preprocessing.image import ImageDataGenerator


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="Path to trained model file (.keras/.h5)")
    ap.add_argument("--test-data", required=True, help="Path to test split directory")
    ap.add_argument("--img-size", type=int, default=300)
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--out", default=None, help="Optional JSON output path")
    return ap.parse_args()


def evaluate_model(model_path: str, test_data_dir: str, img_size: int, batch_size: int):
    model = tf.keras.models.load_model(model_path, compile=False)
    imagenet_mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    imagenet_std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

    def preprocess_fn(img):
        img = tf.image.resize(img, [img_size, img_size])
        img = tf.cast(img, tf.float32) / 255.0
        return (img - imagenet_mean) / imagenet_std

    datagen = ImageDataGenerator(preprocessing_function=preprocess_fn)
    generator = datagen.flow_from_directory(
        test_data_dir,
        target_size=(img_size, img_size),
        batch_size=batch_size,
        class_mode="categorical",
        shuffle=False,
    )

    probs = model.predict(generator, verbose=0)
    y_pred = np.argmax(probs, axis=1)
    y_true = generator.classes
    class_names = list(generator.class_indices.keys())

    cm = confusion_matrix(y_true, y_pred, labels=np.arange(len(class_names)))
    report = classification_report(
        y_true,
        y_pred,
        target_names=class_names,
        labels=np.arange(len(class_names)),
        output_dict=True,
        zero_division=0,
    )
    result = {
        "accuracy": float(report["accuracy"]),
        "macro_precision": float(report["macro avg"]["precision"]),
        "macro_recall": float(report["macro avg"]["recall"]),
        "macro_f1": float(report["macro avg"]["f1-score"]),
        "weighted_f1": float(report["weighted avg"]["f1-score"]),
        "samples": int(len(y_true)),
        "class_names": class_names,
        "per_class": {
            name: {
                "precision": float(report[name]["precision"]),
                "recall": float(report[name]["recall"]),
                "f1": float(report[name]["f1-score"]),
                "support": int(report[name]["support"]),
            }
            for name in class_names
        },
        "confusion_matrix": cm.tolist(),
    }
    return result


def main():
    args = parse_args()
    result = evaluate_model(args.model, args.test_data, args.img_size, args.batch_size)
    print(
        f"Accuracy={result['accuracy']*100:.2f}%  "
        f"Macro-F1={result['macro_f1']:.4f}  Weighted-F1={result['weighted_f1']:.4f}"
    )
    for cls, metrics in result["per_class"].items():
        print(
            f"  {cls}: F1={metrics['f1']:.3f} "
            f"precision={metrics['precision']:.2f} recall={metrics['recall']:.2f} "
            f"support={metrics['support']}"
        )

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)
        print(f"Saved report: {args.out}")


if __name__ == "__main__":
    main()
