"""Evaluate expert or model mask outputs and explicitly calibrated biometric values."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image


def evaluate(manifest):
    mask_scores = defaultdict(list)
    errors = defaultdict(list)
    expected = defaultdict(int)
    with manifest.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            name = row["finding"]
            if row.get("reference_mask"):
                with Image.open(manifest.parent / row["reference_mask"]) as source:
                    reference = np.asarray(source.convert("L")) > 0
                if not reference.any():
                    raise ValueError("Reference mask must contain annotated anatomy")
                prediction = np.zeros_like(reference)
                if row.get("prediction_mask"):
                    with Image.open(manifest.parent / row["prediction_mask"]) as source:
                        prediction = np.asarray(source.convert("L")) > 0
                if prediction.shape != reference.shape:
                    raise ValueError("Mask dimensions differ")
                overlap = np.count_nonzero(reference & prediction)
                mask_scores[name].append((
                    2 * overlap / (reference.sum() + prediction.sum()),
                    overlap / np.count_nonzero(reference | prediction),
                ))
            if row.get("reference_mm"):
                expected[name] += 1
                if row.get("prediction_mm"):
                    values = np.array([row["reference_mm"], row["prediction_mm"]], dtype=float)
                    if not np.isfinite(values).all() or (values <= 0).any():
                        raise ValueError("Measurements must be finite positive millimetres")
                    errors[name].append(float(values[1] - values[0]))
    return {
        "segmentation": {
            name: {"dice": float(np.mean(scores, axis=0)[0]),
                   "iou": float(np.mean(scores, axis=0)[1]), "cases": len(scores)}
            for name, scores in mask_scores.items()
        },
        "biometry": {
            name: {"mae_mm": float(np.mean(np.abs(errors[name]))) if errors[name] else None,
                   "rmse_mm": float(np.sqrt(np.mean(np.square(errors[name])))) if errors[name] else None,
                   "measured": len(errors[name]), "reference_cases": count}
            for name, count in expected.items()
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    print(json.dumps(evaluate(parser.parse_args().manifest), indent=2))
