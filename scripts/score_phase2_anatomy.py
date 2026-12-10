"""Score a frozen anatomical checkpoint on a single selected partition."""
import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
import tensorflow as tf

from radverify.biometry import BiometryExtractor


def score(model_path, manifest, skip, split):
    model = tf.keras.models.load_model(model_path, compile=False)
    size = model.input_shape[1]
    with manifest.open(encoding="utf-8-sig", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row["split"] == split]
    if not rows:
        raise ValueError(f"No annotated examples in {split}")
    dice, iou, errors = [], [], []
    masks = None
    if skip:
        skip.mkdir(parents=True, exist_ok=False)
        masks = skip
    extractor = BiometryExtractor()
    for start in range(0, len(rows), 8):
        batch = rows[start:start + 8]
        originals = []
        inputs = []
        for row in batch:
            with Image.open(manifest.parent / row["image"]) as raw:
                gray = raw.convert("L")
                originals.append(np.asarray(gray))
                inputs.append(np.asarray(gray.resize((size, size), Image.Resampling.BILINEAR))[..., None])
        predictions = model(np.asarray(inputs, dtype=np.float32) / 255.0, training=False).numpy()[..., 0]
        for row, original, prediction in zip(batch, originals, predictions):
            height, width = original.shape
            predicted = cv2.resize(prediction, (width, height), interpolation=cv2.INTER_LINEAR) >= 0.5
            components, ids, stats, _ = cv2.connectedComponentsWithStats(predicted.astype(np.uint8))
            if components > 1:
                predicted = ids == 1 + int(stats[1:, cv2.CC_STAT_AREA].argmax())
            with Image.open(manifest.parent / row["mask"]) as ground_truth:
                reference = np.asarray(ground_truth.convert("L")) > 0
            overlap = int(np.count_nonzero(predicted & reference))
            dice.append(2 * overlap / (int(predicted.sum()) + int(reference.sum())))
            iou.append(overlap / int(np.count_nonzero(predicted | reference)))
            if row.get("spacing_mm") and row.get("hc_mm"):
                measurement = extractor.measure(original, float(row["spacing_mm"]), masks={"head": predicted})["HC"]
                if measurement["value"] is not None:
                    errors.append(measurement["value"] - float(row["hc_mm"]))
            if masks:
                overlay = cv2.cvtColor(original, cv2.COLOR_GRAY2BGR)
                overlay[predicted] = 0.55 * overlay[predicted] + 0.45 * np.array([20, 190, 70])
                cv2.imwrite(str(masks / f"{start}-{Path(row['image']).stem}.png"), overlay)
    return {"cases": len(rows), "dice": float(np.mean(dice)), "iou": float(np.mean(iou)),
            "measured_hc": len(errors), "hc_mae_mm": float(np.mean(np.abs(errors))) if errors else None,
            "hc_rmse_mm": float(np.sqrt(np.mean(np.square(errors)))) if errors else None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--split", choices=("validation", "test"), required=True)
    parser.add_argument("--overlays", type=Path)
    args = parser.parse_args()
    print(json.dumps(score(args.model, args.manifest, args.overlays, args.split), indent=2))
