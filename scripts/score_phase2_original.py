"""Score the recovered original checkpoint using its application preprocessing."""
import argparse
import json
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from PIL import Image
from sklearn.metrics import classification_report, confusion_matrix
import tensorflow as tf

from modules.image_processor import ImageProcessor


def evaluate(checkpoint, dataset, labels):
    case_paths, targets = [], []
    for index, label in enumerate(labels):
        paths = sorted((dataset / "test" / label).glob("*.png"))
        case_paths.extend(paths)
        targets.extend([index] * len(paths))
    if not targets:
        raise ValueError("Expected PNG images in the audited test split")
    model = tf.keras.models.load_model(checkpoint, compile=False)
    processor = ImageProcessor()
    predicted, duration = [], 0.0
    for start in range(0, len(targets), 8):
        values = []
        for path in case_paths[start:start + 8]:
            with Image.open(path) as source:
                image = np.asarray(source.convert("RGB"))
            processed, _ = processor.preprocess(image, grayscale=False, denoise=True)
            values.append(cv2.resize(processed, (224, 224)))
        begin = perf_counter()
        probabilities = model(np.asarray(values), training=False).numpy()
        duration += perf_counter() - begin
        predicted.extend(probabilities.argmax(1))
    index = range(len(labels))
    classification = classification_report(targets, predicted, labels=list(index), target_names=labels,
                                            output_dict=True, zero_division=0)
    return {"test_images": len(targets), "classes": labels,
            "accuracy": classification["accuracy"], "macro_f1": classification["macro avg"]["f1-score"],
            "per_class": classification, "confusion_matrix": confusion_matrix(targets, predicted, labels=list(index)).tolist(),
            "cpu_model_ms_per_image": 1000 * duration / len(targets)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("checkpoint", "dataset", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    label_order = json.loads(Path("models/labels.json").read_text(encoding="utf-8"))
    if json.loads((args.dataset / "labels.json").read_text(encoding="utf-8")) != label_order:
        raise ValueError("Original model and audited cohort labels differ")
    metrics = evaluate(args.checkpoint, args.dataset, label_order)
    args.output.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))
