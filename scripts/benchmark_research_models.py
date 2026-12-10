"""Score audited classification candidates on one fixed held-out split."""
import argparse
import json
import time
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score
import tensorflow as tf

from compare_backbones import make_dataset


def score(model_path, dataset, labels, legacy=False):
    model = tf.keras.models.load_model(model_path, compile=False)
    size = model.input_shape[1]
    batches, _ = make_dataset(dataset, labels, img_size=size, shuffle=False, legacy_preprocess=legacy)
    targets, probabilities, times = [], [], []
    for images, one_hot in batches:
        start = time.perf_counter()
        prediction = model(images, training=False).numpy()
        times.append((time.perf_counter() - start, len(images)))
        probabilities.extend(prediction)
        targets.extend(one_hot.numpy().argmax(axis=1))
    probabilities = np.array(probabilities)
    classes = np.arange(len(labels))
    if (probabilities.shape != (len(targets), len(labels)) or
            not np.isfinite(probabilities).all() or
            (probabilities < 0).any() or not np.allclose(probabilities.sum(axis=1), 1)):
        raise ValueError("Model must emit finite class probabilities in manifest label order")
    prediction = probabilities.argmax(axis=1)
    confidence = probabilities.max(axis=1)
    correct = prediction == targets
    bins = np.minimum((confidence * 15).astype(int), 14)
    ece = sum(
        float(np.mean(mask)) * abs(float(np.mean(correct[mask]) - np.mean(confidence[mask])))
        for index in range(15) if (mask := bins == index).any()
    )
    report = classification_report(targets, prediction, labels=classes,
                                   target_names=labels, output_dict=True, zero_division=0)
    return {
        "accuracy": float(correct.mean()),
        "samples": len(targets),
        "macro_f1": report["macro avg"]["f1-score"],
        "classification_report": report,
        "confusion_matrix": confusion_matrix(targets, prediction, labels=classes).tolist(),
        "roc_auc_macro_ovr": (float(roc_auc_score(targets, probabilities, multi_class="ovr"))
                              if len(labels) > 2 and len(set(targets)) == len(labels) else
                              float(roc_auc_score(targets, probabilities[:, 1]))
                              if len(labels) == 2 and len(set(targets)) == 2 else None),
        "expected_calibration_error_15_bins": ece,
        "brier_multiclass": float(np.mean(np.sum((probabilities - np.eye(len(labels))[targets]) ** 2, axis=1))),
        "mean_model_ms_per_image": 1000 * sum(elapsed for elapsed, _ in times) / len(targets),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("dataset", "baseline", "candidate", "output"):
        parser.add_argument(f"--{field}", type=Path, required=True)
    parser.add_argument("--baseline-labels", type=Path, required=True)
    parser.add_argument("--baseline-legacy-preprocess", action="store_true")
    args = parser.parse_args()
    labels = json.loads((args.dataset / "labels.json").read_text(encoding="utf-8"))
    if json.loads(args.baseline_labels.read_text(encoding="utf-8")) != labels:
        parser.error("Baseline labels must match the dataset classes in order")
    results = {
        "labels": labels,
        "baseline": score(args.baseline, args.dataset / "test", labels, args.baseline_legacy_preprocess),
        "candidate": score(args.candidate, args.dataset / "test", labels),
    }
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "metrics.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    fig, axes = plt.subplots(1, 2, figsize=(8, 4))
    for ax, key, title in zip(axes, ("accuracy", "macro_f1"), ("Accuracy", "Macro F1")):
        ax.bar(["Baseline", "Candidate"], [results[name][key] for name in ("baseline", "candidate")])
        ax.set(title=title, ylim=(0, 1))
    fig.tight_layout()
    fig.savefig(args.output / "comparison.png", dpi=180)
