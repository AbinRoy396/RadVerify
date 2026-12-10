"""Evaluate the API-selected Phase 3 classifier directly on a frozen cohort."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from PIL import Image
from sklearn.metrics import balanced_accuracy_score, classification_report, confusion_matrix

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from modules.research_inference import classify


FEATURES = ROOT / "data/recovery/phase3_features"
OUTPUT = ROOT / "data/recovery"
CLASSES = json.loads((ROOT / "data/phase2/core_prepared/labels.json").read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with np.load(FEATURES / "historical.npz") as frozen:
        paths = np.asarray(frozen["paths"])
        frozen_labels = np.asarray(frozen["labels"], dtype=np.int64)
        view_logits = np.array(frozen["views"], dtype=np.float32, copy=True)
    y_true = np.asarray([CLASSES.index(Path(str(path)).parent.name) for path in paths], dtype=np.int64)
    view_logits -= view_logits.max(axis=-1, keepdims=True)
    view_probabilities = np.exp(view_logits)
    view_probabilities /= view_probabilities.sum(axis=-1, keepdims=True)
    frozen_probabilities = view_probabilities.mean(axis=1)

    registry = json.loads((ROOT / "config/model_registry.json").read_text(encoding="utf-8"))["models"]["phase3"]
    temperature = registry["temperature"]
    frozen_logits = np.log(np.clip(frozen_probabilities, 1e-10, 1.0)) / temperature
    frozen_logits -= frozen_logits.max(axis=1, keepdims=True)
    frozen_probabilities = np.exp(frozen_logits)
    frozen_probabilities /= frozen_probabilities.sum(axis=1, keepdims=True)
    outputs = np.empty((len(paths), len(CLASSES)), dtype=np.float32)
    app_elapsed_ms = np.zeros(len(paths), dtype=np.float32)
    first_result = None

    for index, value in enumerate(paths):
        path = Path(str(value))
        with Image.open(path) as source:
            image = np.asarray(source.convert("RGB"))
        start = perf_counter()
        result = classify(image, device=args.device, heatmap=False)
        app_elapsed_ms[index] = (perf_counter() - start) * 1000
        if result.get("status") != "research_only":
            raise RuntimeError(f"Application classifier unavailable for {path}: {result}")
        if result["model_sha256"] != registry["sha256"]:
            raise RuntimeError(f"Application selected unexpected checkpoint: {result['model_sha256']}")
        if args.device != "auto" and result["device"] != args.device:
            raise RuntimeError(f"Requested {args.device}, received {result['device']}")
        if first_result is None:
            first_result = {key: result.get(key) for key in ("device", "requested_device", "model_sha256")}
        outputs[index] = [result["probabilities"][name] for name in CLASSES]
        if (index + 1) % 250 == 0:
            print(f"processed {index + 1}/{len(paths)}", flush=True)

    y_pred = outputs.argmax(axis=1)
    frozen_pred = frozen_probabilities.argmax(axis=1)
    report = classification_report(y_true, y_pred, labels=list(range(len(CLASSES))),
                                   target_names=CLASSES, output_dict=True, zero_division=0)
    matrix = confusion_matrix(y_true, y_pred, labels=list(range(len(CLASSES))))
    result = {
        "application_model": "phase3",
        "checkpoint": registry["checkpoint"],
        "checkpoint_sha256": registry["sha256"],
        "device": first_result["device"] if first_result else None,
        "samples": int(len(y_true)),
        "accuracy": float((y_true == y_pred).mean()),
        "frozen_feature_label_agreement": float((y_true == frozen_labels).mean()),
        "application_label_agreement_with_frozen_pipeline": float((y_pred == frozen_pred).mean()),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "macro_f1": float(report["macro avg"]["f1-score"]),
        "weighted_f1": float(report["weighted avg"]["f1-score"]),
        "confusion_matrix": matrix.tolist(),
        "per_class": {
            name: {
                "precision": float(report[name]["precision"]),
                "recall": float(report[name]["recall"]),
                "f1": float(report[name]["f1-score"]),
                "support": int(report[name]["support"]),
            } for name in CLASSES
        },
        "maximum_absolute_probability_difference_vs_frozen": float(np.abs(outputs - frozen_probabilities).max()),
        "mean_absolute_probability_difference_vs_frozen": float(np.abs(outputs - frozen_probabilities).mean()),
        "classification_latency_ms": {
            "median": float(np.median(app_elapsed_ms)),
            "p95": float(np.quantile(app_elapsed_ms, .95)),
            "total": float(app_elapsed_ms.sum()),
        },
    }
    (args.output / "application_evaluation_results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    np.savez_compressed(args.output / "application_predictions.npz", paths=paths, y_true=y_true,
                        y_pred=y_pred, probabilities=outputs, frozen_predictions=frozen_pred, frozen_probabilities=frozen_probabilities)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
