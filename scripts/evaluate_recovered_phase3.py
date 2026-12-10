"""Reproduce metrics from the recovered Phase 3 checkpoint feature NPZ files."""
import json
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import balanced_accuracy_score, classification_report, confusion_matrix

ROOT = Path(__file__).resolve().parents[1]
FEATURES = ROOT / "data/recovery/phase3_features"
OUTPUT = ROOT / "data/recovery"
CLASSES = json.loads((ROOT / "data/phase2/core_prepared/labels.json").read_text(encoding="utf-8"))
SELECTION = json.loads((ROOT / "data/phase3/selection.json").read_text(encoding="utf-8"))


def main():
    results = {
        "checkpoint": "data/phase3/v2s_256/best.pt",
        "checkpoint_sha256": "d5759da6d77e664ac2722d741d0947783b6dcea385bb9137e5031e4f83186d0b",
        "architecture": "efficientnet_v2_s",
        "input_resolution": 256,
        "classes": CLASSES,
        "selection": SELECTION,
    }
    raw = OUTPUT / "raw_predictions"
    raw.mkdir(parents=True, exist_ok=True)

    for cohort in ("historical", "external"):
        with np.load(FEATURES / f"{cohort}.npz") as case:
            logits = np.asarray(case["views"]) if SELECTION["tta"] else np.asarray(case["logits"])
            paths = np.asarray(case["paths"])
            true_names = np.asarray([str(Path(path).parts[-2]) for path in paths])

        logits = torch.from_numpy(logits)
        if SELECTION["tta"]:
            view_probabilities = torch.softmax(logits, dim=-1)
            probabilities = view_probabilities.mean(dim=1).clamp_min(1e-10)
        else:
            probabilities = torch.softmax(logits, dim=-1)
        probabilities = torch.softmax(torch.log(probabilities) / SELECTION["temperature"], dim=-1).numpy()
        y_true = np.asarray([CLASSES.index(name) for name in true_names])
        y_pred = probabilities.argmax(axis=1)
        present_labels = np.unique(y_true)
        present_classes = [CLASSES[index] for index in present_labels]
        present_report = classification_report(
            y_true, y_pred, labels=present_labels, target_names=present_classes,
            output_dict=True, zero_division=0,
        )
        report = classification_report(
            y_true, y_pred, labels=list(range(len(CLASSES))), target_names=CLASSES,
            output_dict=True, zero_division=0,
        )
        matrix = confusion_matrix(y_true, y_pred, labels=list(range(len(CLASSES))))
        results[cohort] = {
            "samples": int(len(y_true)),
            "accuracy": float((y_true == y_pred).mean()),
            "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
            "macro_precision": float(present_report["macro avg"]["precision"]),
            "macro_recall": float(present_report["macro avg"]["recall"]),
            "macro_f1": float(present_report["macro avg"]["f1-score"]),
            "weighted_f1": float(report["weighted avg"]["f1-score"]),
            "confusion_matrix": matrix.tolist(),
            "per_class": {
                name: {
                    "precision": float(report[name]["precision"]),
                    "recall": float(report[name]["recall"]),
                    "f1": float(report[name]["f1-score"]),
                    "support": int(report[name]["support"]),
                }
                for name in CLASSES
            },
        }
        np.savez_compressed(raw / f"{cohort}_predictions.npz", paths=paths,
                            y_true=y_true, y_pred=y_pred, probabilities=probabilities)

    (OUTPUT / "evaluation_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
