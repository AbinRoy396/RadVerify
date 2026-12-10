"""Train femur caliper localisation with the UCL/Fetal Planes manual annotations."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
import tensorflow as tf

from scripts.train_anatomy import build_unet


def load_rows(annotations, images):
    groups = {}
    hashes = {}
    conflicts = set()
    rows = []
    rejected = Counter()
    for partition in ("Train", "Test"):
        with (annotations / f"Femur_{partition}.csv").open(encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                patient = row["Patient"]
                fold = ("test" if partition == "Test" else
                        "validation" if hashlib.sha256(patient.encode()).digest()[0] < 50 else "train")
                if groups.setdefault(patient, fold) != fold:
                    raise ValueError("Patient appears in multiple landmark folds")
                path = images / row["image_name"]
                if not path.is_file():
                    rejected["unavailable_image"] += 1
                    continue
                with Image.open(path) as source:
                    image = source.convert("L")
                digest = hashlib.sha256(image.tobytes()).digest()
                if digest in hashes:
                    if hashes[digest] != fold:
                        conflicts.add(digest)
                        rejected["cross_split_duplicate"] += 1
                    else:
                        rejected["duplicate"] += 1
                    continue
                try:
                    spacing = float(row["px_to_mm_rate"])
                    points = np.array(sorted([(float(row[f"fl_{i}_x"]), float(row[f"fl_{i}_y"]))
                                             for i in (1, 2)]), dtype=np.float32)
                except ValueError:
                    rejected["unparseable_reference"] += 1
                    continue
                if (not np.isfinite(spacing) or spacing <= 0 or not np.isfinite(points).all()
                        or (points < 0).any() or (points >= image.size).any()):
                    rejected["invalid_reference"] += 1
                    continue
                hashes[digest] = fold
                rows.append((digest, (fold, image, spacing, points)))
    retained = [row for digest, row in rows if digest not in conflicts]
    rejected["cross_split_duplicate"] += len(conflicts)
    print({"folds": dict(Counter(row[0] for row in retained)), "rejected": dict(rejected)}, flush=True)
    return retained


def tensors(rows, size):
    ys, xs = np.mgrid[:size, :size]
    images, targets = [], []
    for _, image, _, points in rows:
        centers = points / np.array(image.size) * size
        heatmaps = np.exp(-((xs[..., None] - centers[:, 0])**2 + (ys[..., None] - centers[:, 1])**2) / 8)
        images.append(np.asarray(image.resize((size, size), Image.Resampling.BILINEAR))[..., None] / 255)
        targets.append(heatmaps)
    return np.asarray(images, dtype=np.float32), np.asarray(targets, dtype=np.float32)


def main(args):
    tf.keras.utils.set_random_seed(42)
    rows = load_rows(args.annotations, args.images)
    training, valid, test = ([row for row in rows if row[0] == fold]
                             for fold in ("train", "validation", "test"))
    if not (training and valid and test):
        raise ValueError("Training, validation and test each need annotated images")
    model = build_unet(args.size, attention=False)
    outputs = tf.keras.layers.Conv2D(2, 1, activation="sigmoid")(model.layers[-2].output)
    model = tf.keras.Model(model.input, outputs)
    def loss(expected, actual):
        return tf.reduce_mean((1 + 14 * expected) * tf.square(expected - actual), axis=(1, 2, 3))
    model.compile(optimizer=tf.keras.optimizers.AdamW(learning_rate=0.0005), loss=loss, jit_compile=False)
    args.output.mkdir(parents=True, exist_ok=False)
    saved = args.output / "best.keras"
    model.fit(*tensors(training, args.size), validation_data=tensors(valid, args.size),
              batch_size=8, epochs=args.epochs, verbose=2,
              callbacks=[tf.keras.callbacks.ModelCheckpoint(saved, save_best_only=True),
                         tf.keras.callbacks.EarlyStopping(patience=5)])
    model = tf.keras.models.load_model(saved, compile=False)
    values, _ = tensors(test, args.size)
    predictions = model.predict(values, batch_size=8, verbose=0)
    endpoint_error, measurement_error = [], []
    for (_, image, spacing, target), predicted in zip(test, predictions):
        positions = np.array([
            np.unravel_index(scores.argmax(), scores.shape)[::-1]
            for scores in np.moveaxis(predicted, -1, 0)
        ]) * np.array(image.size) / args.size
        error = np.linalg.norm((positions - target) * spacing, axis=1)
        error_flipped = np.linalg.norm((positions[::-1] - target) * spacing, axis=1)
        endpoint_error.append(min(error.mean(), error_flipped.mean()))
        measurement_error.append(float((np.linalg.norm(np.diff(positions, axis=0)) -
                                        np.linalg.norm(np.diff(target, axis=0))) * spacing))
    result = {"test_cases": len(test), "mean_endpoint_error_mm": float(np.mean(endpoint_error)),
              "fl_mae_mm": float(np.mean(np.abs(measurement_error))),
              "fl_rmse_mm": float(np.sqrt(np.mean(np.square(measurement_error))))}
    (args.output / "results.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("annotations", "images", "output"):
        parser.add_argument(f"--{field}", type=Path, required=True)
    parser.add_argument("--size", type=int, default=96)
    parser.add_argument("--epochs", type=int, default=8)
    main(parser.parse_args())
