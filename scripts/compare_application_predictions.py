"""Compare paired CPU and CUDA results on the fixed historical cohort."""
import argparse
import json
from pathlib import Path

import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    root = parser.parse_args().directory
    results = {profile: json.loads((root / profile / "application_evaluation_results.json").read_text())
               for profile in ("cpu", "cuda")}
    for profile, result in results.items():
        if result["device"] != profile or result["samples"] != 2307:
            raise ValueError(f"Unexpected input for {profile}")
    if results["cpu"]["checkpoint_sha256"] != results["cuda"]["checkpoint_sha256"]:
        raise ValueError("Models differ")
    with np.load(root/"cpu/application_predictions.npz") as cpu, np.load(root/"cuda/application_predictions.npz") as gpu:
        for key in ("paths", "y_true", "frozen_predictions", "frozen_probabilities"):
            if not np.array_equal(cpu[key], gpu[key]):
                raise ValueError(f"Unpaired evaluations: {key}")
        disagreement = cpu["y_pred"] != gpu["y_pred"]
        error = np.abs(cpu["probabilities"] - gpu["probabilities"])
        summary = {
            "samples": len(disagreement),
            "checkpoint_sha256": results["cpu"]["checkpoint_sha256"],
            "predicted_label_agreement": float(1 - disagreement.mean()),
            "disagreement_count": int(disagreement.sum()),
            "mean_absolute_probability_difference": float(error.mean()),
            "maximum_absolute_probability_difference": float(error.max()),
            "profiles": results,
        }
        text = json.dumps(summary, indent=2)
        (root/"comparison.json").write_text(text+"\n", encoding="utf-8")
        print(text)


if __name__ == "__main__":
    main()
