"""Train a binary U-Net or Attention U-Net on patient-labelled expert masks."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
import tensorflow as tf


def load_partitions(manifest, size, group_column='patient'):
    patients, pixels = {}, {}
    data = {"train": [], "validation": []}
    with manifest.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            split, patient = row["split"], row[group_column].strip()
            if split not in {"train", "validation", "test"} or not patient:
                raise ValueError("Every row requires a group identifier and recognized split")
            if patients.setdefault(patient, split) != split:
                raise ValueError("Group overlap between splits")
            if split not in data:
                continue
            with Image.open(manifest.parent / row["image"]) as source:
                image = np.asarray(source.convert("L"))
            with Image.open(manifest.parent / row["mask"]) as source:
                mask = np.asarray(source.convert("L"))
            if image.shape != mask.shape or not (mask > 0).any():
                raise ValueError("Expected a filled expert mask matching the original image dimensions")
            digest = hashlib.sha256(str(image.shape).encode() + image.tobytes()).digest()
            if pixels.setdefault(digest, split) != split:
                raise ValueError("Decoded-pixel duplicate spans splits")
            image = Image.fromarray(image).resize((size, size), Image.Resampling.BILINEAR)
            mask = Image.fromarray(mask).resize((size, size), Image.Resampling.NEAREST)
            data[split].append((np.asarray(image)[..., None] / 255.0, (np.asarray(mask)[..., None] > 0)))
    if not all(data.values()):
        raise ValueError("Training and validation require annotated cases")
    return {split: tuple(np.asarray(values, dtype=np.float32) for values in zip(*rows))
            for split, rows in data.items()}


def build_unet(size, attention):
    layers = tf.keras.layers

    def block(x, filters):
        for _ in range(2):
            x = layers.Conv2D(filters, 3, padding="same", activation="relu")(x)
        return x

    inputs = layers.Input((size, size, 1))
    x, skips = inputs, []
    for filters in (32, 64, 128):
        x = block(x, filters)
        skips.append(x)
        x = layers.MaxPool2D()(x)
    x = block(x, 256)
    for filters, skip in zip((128, 64, 32), reversed(skips)):
        x = layers.Conv2DTranspose(filters, 2, strides=2)(x)
        if attention:
            gate = layers.Add()([layers.Conv2D(filters, 1)(x), layers.Conv2D(filters, 1)(skip)])
            gate = layers.Conv2D(1, 1, activation="sigmoid")(layers.ReLU()(gate))
            skip = layers.Multiply()([skip, gate])
        x = block(layers.Concatenate()([x, skip]), filters)
    return tf.keras.Model(inputs, layers.Conv2D(1, 1, activation="sigmoid", dtype="float32")(x))


def loss(reference, prediction):
    axes = (1, 2, 3)
    overlap = tf.reduce_sum(reference * prediction, axis=axes)
    total = tf.reduce_sum(reference + prediction, axis=axes)
    dice_error = 1 - (2 * overlap + 1) / (total + 1)
    bce = tf.keras.losses.binary_crossentropy(reference, prediction)
    return tf.reduce_mean(bce, axis=(1, 2)) + dice_error


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--group-column", choices=("patient", "exam", "case"), default="patient")
    parser.add_argument("--size", type=int, default=256)
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--attention", action="store_true")
    args = parser.parse_args()
    if args.size < 8 or args.size % 8 or min(args.epochs, args.batch_size) < 1:
        parser.error("Use a positive input size divisible by eight and positive epochs and batch size")
    tf.keras.utils.set_random_seed(42)
    if tf.config.list_physical_devices("GPU"):
        tf.keras.mixed_precision.set_global_policy("mixed_float16")
    data = load_partitions(args.manifest, args.size, args.group_column)
    args.output.mkdir(parents=True, exist_ok=False)
    model = build_unet(args.size, args.attention)
    model.compile(optimizer=tf.keras.optimizers.AdamW(learning_rate=3e-4), loss=loss)
    history = model.fit(
        *data["train"], validation_data=data["validation"],
        epochs=args.epochs, batch_size=args.batch_size,
        callbacks=[
            tf.keras.callbacks.ModelCheckpoint(args.output / "best.keras", save_best_only=True),
            tf.keras.callbacks.EarlyStopping(patience=8),
            tf.keras.callbacks.ReduceLROnPlateau(patience=3),
        ],
    )
    (args.output / "history.json").write_text(json.dumps(history.history, indent=2), encoding="utf-8")
