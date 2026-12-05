"""Audit HC geometry and segmentation thresholds on development images."""
import argparse
import csv
import json
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
import tensorflow as tf


def measurements(mask, spacing):
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return {}
    contour = max(contours, key=cv2.contourArea)
    points = contour[:, 0, :].astype(np.float32)
    if len(points) < 5 or cv2.contourArea(contour) <= 0:
        return {}
    height, width = mask.shape
    if np.any(points <= 0) or np.any(points >= [width - 1, height - 1]):
        return {}
    physical = (points * spacing).astype(np.float32)
    result = {}
    for key, estimator in (("least_squares", cv2.fitEllipse), ("ams", cv2.fitEllipseAMS),
                           ("direct", cv2.fitEllipseDirect)):
        try:
            _, (a, b), _ = estimator(physical)
        except cv2.error:
            continue
        if min(a, b) > 0 and np.isfinite([a, b]).all():
            h = ((a - b) / (a + b)) ** 2
            result[key] = float(np.pi * (a + b) / 2 * (1 + 3 * h / (10 + np.sqrt(4 - 3*h))))
    return result


def stats(rows, total):
    errors = np.array([pred - ref for _, ref, pred in rows])
    absolute = np.abs(errors)
    std = errors.std(ddof=1)
    return {"coverage": len(rows)/total, "n": len(rows), "mae_mm": float(absolute.mean()),
            "rmse_mm": float(np.sqrt(np.mean(errors**2))), "median_absolute_mm": float(np.median(absolute)),
            "absolute_p95_mm": float(np.quantile(absolute, .95)), "bias_mm": float(errors.mean()),
            "limits_of_agreement_mm": (errors.mean() + 1.96 * std * np.array([-1, 1])).tolist()}


def main(historical=False):
    root = Path("data/phase2")
    output = Path("data/phase3")
    fold = "test" if historical else "validation"
    cases = [row for row in csv.DictReader((root/"hc18.csv").open()) if row["split"] == fold]
    methods = {}
    if historical:
        winner = json.loads((output/"hc_geometry.json").read_text())["selected"]
        model_and_threshold, _ = winner.split("/")
        models = (model_and_threshold.rsplit("_", 1)[0],)
        thresholds = (float(model_and_threshold.rsplit("_", 1)[1]),)
    else:
        models, thresholds = ("hc18_unet", "hc18_attention"), (.35, .5, .65, .75)
    for name in models:
        model = tf.keras.models.load_model(root/name/"best.keras", compile=False)
        size = model.input_shape[1]
        for start in range(0, len(cases), 8):
            batch = cases[start:start+8]
            frames = [Image.open(root/r["image"]).convert("L") for r in batch]
            inputs = np.stack([np.asarray(im.resize((size,size),Image.Resampling.BILINEAR)) for im in frames])
            predictions = model(inputs[...,None].astype(np.float32)/255, training=False).numpy()[...,0]
            for row, frame, probability in zip(batch, frames, predictions):
                spacing, reference = float(row["spacing_mm"]), float(row["hc_mm"])
                variants = {"expert_mask": np.asarray(Image.open(root/row["mask"]).convert("L")) > 0}
                restored = cv2.resize(probability,frame.size,interpolation=cv2.INTER_LINEAR)
                variants.update({f"{name}_{threshold:.2f}": restored >= threshold
                                 for threshold in thresholds})
                for key, mask in variants.items():
                    if key == "expert_mask" and name != "hc18_unet":
                        continue
                    for method, measurement in measurements(mask,spacing).items():
                        methods.setdefault(f"{key}/{method}",[]).append((row["image"],reference,measurement))
    summary = {key: stats(rows,len(cases)) for key,rows in methods.items()}
    if not historical:
        winner = min((key for key in summary if not key.startswith("expert_mask")
                      and summary[key]["coverage"] >= .98), key=lambda key: summary[key]["mae_mm"])
    report = {"split": "Historical HC18 test" if historical else "HC18 development validation",
              "grouping": "exam-disjoint; patient identifiers unavailable",
              "selected":winner,"methods":summary if not historical else {winner:summary[winner]},
              "outliers":sorted(methods[winner],key=lambda row: abs(row[2]-row[1]),reverse=True)[:10]}
    suffix = "_historical" if historical else ""
    (output/f"hc_geometry{suffix}.json").write_text(json.dumps(report,indent=2))
    ref, pred = np.asarray([list(row[1:]) for row in methods[winner]]).T
    fig, ax = plt.subplots(figsize=(7,4))
    ax.scatter((ref+pred)/2,pred-ref,s=13,alpha=.7)
    result = summary[winner]
    for line in [result["bias_mm"],*result["limits_of_agreement_mm"]]:
        ax.axhline(line,color="#087f8c",ls="--")
    ax.set(xlabel="Mean HC (mm)",ylabel="Prediction minus reference (mm)",
           title=report["split"])
    fig.tight_layout()
    fig.savefig(output/f"hc_bland_altman{suffix}.png",dpi=180)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--historical",action="store_true")
    main(parser.parse_args().historical)
