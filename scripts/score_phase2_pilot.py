"""Evaluate frozen four-class pilot and an exploratory paired legacy subset."""
import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import Image
from scipy.optimize import minimize_scalar
from scipy.special import softmax
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
import tensorflow as tf

from scripts.compare_backbones import make_dataset


def probabilities(path, dataset, labels, split):
    model = tf.keras.models.load_model(path, compile=False)
    batches, _ = make_dataset(dataset / split, labels, shuffle=False)
    scores, targets = [], []
    total = 0.0
    for images, actual in batches:
        start = perf_counter()
        scores.extend(model(images, training=False).numpy())
        total += perf_counter() - start
        targets.extend(actual.numpy().argmax(axis=1))
    return np.asarray(scores), np.asarray(targets), 1000 * total / len(targets)


def log_likelihood(probabilities, targets):
    return float(-np.log(probabilities[np.arange(len(targets)), targets].clip(1e-8)).mean())


def ece(probabilities, targets):
    confidence, predictions = probabilities.max(1), probabilities.argmax(1)
    bucket = (confidence * 15).astype(int).clip(max=14)
    return float(sum(mask.mean() * abs(confidence[mask].mean() - (predictions[mask] == targets[mask]).mean())
                     for index in range(15) if (mask := bucket == index).any()))


def report(scores, targets, labels):
    index = list(range(len(labels)))
    guesses = scores.argmax(1)
    return {
        "samples": len(guesses),
        "accuracy": accuracy_score(targets, guesses),
        "macro_f1": f1_score(targets, guesses, average="macro", labels=index, zero_division=0),
        "per_class": classification_report(targets, guesses, labels=index, target_names=labels,
                                           output_dict=True, zero_division=0),
        "confusion_matrix": confusion_matrix(targets, guesses, labels=index).tolist(),
    }


def paired_comparison(dataset, baseline_path, baseline_labels, labels, test_scores, test_targets):
    import cv2
    from modules.image_processor import ImageProcessor

    baseline = tf.keras.models.load_model(baseline_path, compile=False)
    processor = ImageProcessor()
    shared = [label for label in baseline_labels if label in labels]
    paths, truth = [], []
    for name in labels:
        if name not in shared:
            continue
        for image_path in sorted((dataset / "test" / name).iterdir()):
            if image_path.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp"}:
                paths.append(image_path)
                truth.append(name)
    class_array = np.asarray(labels)
    known = np.isin(class_array[test_targets], shared)
    if list(class_array[test_targets[known]]) != truth:
        raise ValueError("Paired test order differs from candidate prediction order")
    new_predictions = class_array[test_scores.argmax(1)[known]]
    old_predictions = []
    prediction_time = 0.0
    for start in range(0, len(truth), 8):
        legacy_batch = []
        for path in paths[start:start + 8]:
            with Image.open(path) as source:
                rgb = np.asarray(source.convert("RGB"))
            legacy, _ = processor.preprocess(rgb, grayscale=False, denoise=True)
            legacy_batch.append(cv2.resize(legacy, (224, 224)))
        timer = perf_counter()
        output = baseline(np.asarray(legacy_batch), training=False).numpy()
        prediction_time += perf_counter() - timer
        old_predictions.extend(baseline_labels[index] for index in output.argmax(1))
    return {
        "samples": len(truth), "shared_labels": shared,
        "baseline": {"accuracy": accuracy_score(truth, old_predictions),
                     "macro_f1": f1_score(truth, old_predictions, labels=shared, average="macro", zero_division=0),
                     "inference_ms_per_image": 1000 * prediction_time / len(truth),
                     "confusion_matrix": confusion_matrix(truth, old_predictions, labels=baseline_labels).tolist()},
        "candidate": {"accuracy": accuracy_score(truth, new_predictions),
                      "macro_f1": f1_score(truth, new_predictions, labels=shared, average="macro", zero_division=0)},
        "scope": "Paired evaluation on shared reference labels. Other predictions count as errors.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("dataset", "checkpoint", "baseline", "baseline-labels", "output"):
        parser.add_argument(f"--{field}", type=Path, required=True)
    parser.add_argument("--ood-directory", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    labels = json.loads((args.dataset / "labels.json").read_text(encoding="utf-8"))
    baseline_labels = json.loads(args.baseline_labels.read_text(encoding="utf-8"))
    calibration, calibration_targets, _ = probabilities(args.checkpoint, args.dataset, labels, "calibration")
    log_probabilities = np.log(calibration.clip(1e-8))
    def objective(temperature):
        return log_likelihood(softmax(log_probabilities / temperature, axis=1), calibration_targets)
    fit = minimize_scalar(objective, bounds=(0.2, 8.0), method="bounded")
    test, targets, elapsed = probabilities(args.checkpoint, args.dataset, labels, "test")
    calibrated = softmax(np.log(test.clip(1e-8)) / fit.x, axis=1)
    result = report(test, targets, labels)
    result.update(labels=labels, calibration_n=len(calibration_targets), temperature=fit.x,
                  ece_before=ece(test, targets), ece_after=ece(calibrated, targets),
                  nll_before=log_likelihood(test, targets), nll_after=log_likelihood(calibrated, targets),
                  inference_ms_per_image=elapsed,
                  paired_subset=paired_comparison(args.dataset, args.baseline, baseline_labels, labels, test, targets))
    if args.ood_directory:
        from sklearn.metrics import roc_auc_score

        calibrated_validation = softmax(log_probabilities / fit.x, axis=1)
        cutoff = float(np.quantile(calibrated_validation.max(1), 0.05))
        unknown, _, _ = probabilities(args.checkpoint, args.ood_directory,
                                      ["maternal_cervix", "other_plane"], "test")
        unknown_scores = softmax(np.log(unknown.clip(1e-8)) / fit.x, axis=1).max(1)
        known_scores = calibrated.max(1)
        result["abstention"] = {
            "threshold": cutoff, "known_test_coverage": float((known_scores >= cutoff).mean()),
            "ood_cases": len(unknown_scores), "ood_rejection_rate": float((unknown_scores < cutoff).mean()),
            "ood_roc_auc": float(roc_auc_score(
                [0] * len(known_scores) + [1] * len(unknown_scores),
                -np.concatenate([known_scores, unknown_scores]))),
        }
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
