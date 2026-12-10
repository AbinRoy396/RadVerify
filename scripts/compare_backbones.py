"""
Backbone and resolution comparison for RadVerify classifier.

This script trains and evaluates multiple model configurations:
- EfficientNet-B0, B1, B2, B3 at 224x224
- EfficientNet-B0 at 224x224, 260x260, 300x300
- ResNet50, ResNet101 at 224x224

Usage:
  python scripts/compare_backbones.py \
    --dataset data/structure_dataset_core6_v1_with_cal \
    --output logs/backbone_comparison
"""

from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import tensorflow as tf
from tensorflow.keras.applications import (
    EfficientNetB0, EfficientNetB1, EfficientNetB2, EfficientNetB3,
    ResNet50, ResNet101, EfficientNetV2S, ConvNeXtTiny,
)
from tensorflow.keras.layers import GlobalAveragePooling2D, Dense, Dropout, BatchNormalization
from tensorflow.keras.models import Model
from tensorflow.keras.optimizers import AdamW
from tensorflow.keras.callbacks import ModelCheckpoint, EarlyStopping, ReduceLROnPlateau

# Backbone configurations
BACKBONE_CONFIGS = {
    "efficientnet_b0": {"fn": EfficientNetB0, "input_size": 224, "params": 5.3},
    "efficientnet_v2_s": {"fn": EfficientNetV2S, "input_size": 224},
    "convnext_tiny": {"fn": ConvNeXtTiny, "input_size": 224},
    "efficientnet_b1": {"fn": EfficientNetB1, "input_size": 240, "params": 7.8},
    "efficientnet_b2": {"fn": EfficientNetB2, "input_size": 260, "params": 9.1},
    "efficientnet_b3": {"fn": EfficientNetB3, "input_size": 300, "params": 12.2},
    "resnet50": {"fn": ResNet50, "input_size": 224, "params": 25.6},
    "resnet101": {"fn": ResNet101, "input_size": 224, "params": 44.6},
}

# Resolution sweep for EfficientNet-B0
RESOLUTION_SWEEP = [224, 260, 300, 380]


def build_model(backbone_fn, num_classes, input_size, dropout_head=0.4, dropout_mid=0.3):
    """Build model with specified backbone."""
    base = backbone_fn(weights='imagenet', include_top=False, input_shape=(input_size, input_size, 3))
    base.trainable = False
    
    inputs = tf.keras.Input((input_size, input_size, 3))
    pixels = inputs
    if backbone_fn in (ResNet50, ResNet101):
        pixels = tf.keras.applications.resnet.preprocess_input(pixels)
    x = base(pixels, training=False)
    x = GlobalAveragePooling2D()(x)
    x = BatchNormalization()(x)
    x = Dense(512, activation='relu')(x)
    x = Dropout(dropout_head)(x)
    x = BatchNormalization()(x)
    x = Dense(256, activation='relu')(x)
    x = Dropout(dropout_mid)(x)
    out = Dense(num_classes, activation='softmax', dtype='float32')(x)
    
    model = Model(inputs=inputs, outputs=out)
    return model, base


def make_dataset(directory, class_names, img_size=224, batch_size=16, augment=False, 
                 oversample=False, target_per_class=None, shuffle=True, legacy_preprocess=False):
    """Create tf.data.Dataset from directory."""
    paths, labels = [], []
    class_to_idx = {c: i for i, c in enumerate(class_names)}
    counts = {c: 0 for c in class_names}
    
    for cls in class_names:
        cls_dir = os.path.join(directory, cls)
        if not os.path.isdir(cls_dir):
            continue
        files = [os.path.join(cls_dir, f) for f in sorted(os.listdir(cls_dir))
                 if f.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp'))]
        counts[cls] = len(files)
        
        if oversample and target_per_class and 0 < len(files) < target_per_class:
            repeats = (target_per_class + len(files) - 1) // len(files)
            files = (files * repeats)[:target_per_class]
        
        paths.extend(files)
        labels.extend([class_to_idx[cls]] * len(files))
    
    if not paths:
        raise ValueError(f"No supported images found in {directory}")
    if augment and any(count == 0 for count in counts.values()):
        raise ValueError(f"Training split has missing classes: {counts}")

    def load_and_preprocess(path, label):
        img = tf.io.read_file(path)
        img = tf.image.decode_image(img, channels=3, expand_animations=False)
        if legacy_preprocess:
            img = tf.image.resize(img, [img_size + 32, img_size + 32]) / 255.0
            img = tf.image.resize(img, [img_size, img_size])
            img = (img - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
        else:
            img = tf.image.resize_with_pad(img, img_size, img_size)
        if augment:
            img = tf.image.random_brightness(img, 12.0)
            img = tf.image.random_contrast(img, 0.92, 1.08)
            img = tf.clip_by_value(img, 0.0, 255.0)
        return img, tf.one_hot(label, len(class_names))

    paths_t = tf.constant(paths)
    labels_t = tf.constant(labels, dtype=tf.int32)
    
    ds = tf.data.Dataset.from_tensor_slices((paths_t, labels_t))
    if shuffle:
        ds = ds.shuffle(len(paths), reshuffle_each_iteration=True)
    ds = ds.map(load_and_preprocess, num_parallel_calls=tf.data.AUTOTUNE)
    ds = ds.batch(batch_size).prefetch(tf.data.AUTOTUNE)
    return ds, len(paths)


def evaluate_model(model, dataset, class_names):
    """Evaluate model on dataset."""
    all_true, all_pred = [], []
    for imgs, lbls in dataset:
        preds = model.predict(imgs, verbose=0)
        all_true.extend(np.argmax(lbls.numpy(), axis=1))
        all_pred.extend(np.argmax(preds, axis=1))
    
    all_true = np.array(all_true)
    all_pred = np.array(all_pred)
    n = len(class_names)
    cm = np.zeros((n, n), dtype=int)
    for t, p in zip(all_true, all_pred):
        cm[t, p] += 1
    
    per_class = {}
    for i, name in enumerate(class_names):
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn = cm[i, :].sum() - tp
        pr = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rc = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * pr * rc / (pr + rc) if (pr + rc) > 0 else 0.0
        per_class[name] = {
            'precision': round(pr, 4), 'recall': round(rc, 4),
            'f1': round(f1, 4), 'support': int(cm[i].sum())
        }
    
    acc = float(np.mean(all_true == all_pred))
    macro_f1 = float(np.mean([m['f1'] for m in per_class.values()]))
    return {
        'accuracy': round(acc, 4),
        'macro_f1': round(macro_f1, 4),
        'per_class': per_class,
        'confusion_matrix': cm.tolist(),
    }


def train_and_evaluate(config_name, backbone_fn, train_dir, val_dir, 
                       class_names, input_size, batch_size, epochs, output_dir):
    """Train and evaluate a single configuration."""
    print(f"\n{'='*60}")
    print(f"Training: {config_name} (input={input_size}x{input_size})")
    print(f"{'='*60}")
    
    # Build datasets
    train_ds, n_train = make_dataset(train_dir, class_names, img_size=input_size, 
                                     batch_size=batch_size, augment=True, oversample=True,
                                     target_per_class=max(
                                         sum(p.suffix.lower() in {'.jpg', '.jpeg', '.png', '.bmp'}
                                             for p in (train_dir / name).glob('*') if p.is_file())
                                         for name in class_names
                                     ))
    val_ds, _ = make_dataset(val_dir, class_names, img_size=input_size, 
                                 batch_size=batch_size, augment=False)
    
    steps_per_epoch = (n_train + batch_size - 1) // batch_size
    
    # Build model
    model, base = build_model(backbone_fn, len(class_names), input_size)
    
    # Phase 1: Head only
    base.trainable = False
    model.compile(
        optimizer=AdamW(weight_decay=1e-4, learning_rate=5e-4),
        loss=tf.keras.losses.CategoricalCrossentropy(label_smoothing=0.02),
        metrics=['accuracy'],
        jit_compile=False,
    )
    
    callbacks = [
        ModelCheckpoint(
            os.path.join(output_dir, f'{config_name}_best.keras'),
            monitor='val_accuracy', save_best_only=True, verbose=0
        ),
        EarlyStopping(monitor='val_accuracy', patience=10, restore_best_weights=True, min_delta=0.005),
        ReduceLROnPlateau(monitor='val_loss', factor=0.5, patience=3, min_lr=1e-7),
    ]
    
    start = time.time()
    h1 = model.fit(train_ds, validation_data=val_ds, epochs=epochs//3, 
                   steps_per_epoch=steps_per_epoch, callbacks=callbacks, verbose=1)
    
    # Phase 2: Fine-tune top layers
    base.trainable = True
    for layer in base.layers[:-80]:
        layer.trainable = False
    model.compile(
        optimizer=AdamW(weight_decay=1e-4, learning_rate=1e-5),
        loss=tf.keras.losses.CategoricalCrossentropy(label_smoothing=0.02),
        metrics=['accuracy'],
        jit_compile=False,
    )
    
    h2 = model.fit(train_ds, validation_data=val_ds, epochs=epochs, 
                   initial_epoch=epochs//3, steps_per_epoch=steps_per_epoch,
                   callbacks=callbacks, verbose=1)
    
    train_time = time.time() - start
    
    # Evaluate
    print("Evaluating...")
    checkpoint = os.path.join(output_dir, f"{config_name}_best.keras")
    model = tf.keras.models.load_model(checkpoint, compile=False)
    val_metrics = evaluate_model(model, val_ds, class_names)
    
    return {
        'config': config_name,
        'input_size': input_size,
        'train_time_sec': round(train_time, 1),
        'val_metrics': val_metrics,
        'epochs': epochs,
        'batch_size': batch_size,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", required=True, help="Dataset root with train and validation splits")
    parser.add_argument("--output", default="logs/backbone_comparison")
    parser.add_argument("--labels", default="models/labels.json")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--mode", choices=["backbones", "resolutions", "all"], default="all")
    parser.add_argument("--backbone", choices=BACKBONE_CONFIGS, action="append",
                        help="Limit the comparison to named backbones")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.epochs < 3 or args.batch_size < 1:
        parser.error("Use at least three epochs and a positive batch size")
    tf.keras.utils.set_random_seed(args.seed)
    if tf.config.list_physical_devices("GPU"):
        tf.keras.mixed_precision.set_global_policy("mixed_float16")
    
    dataset_root = Path(args.dataset)
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    with open(args.labels) as f:
        class_names = json.load(f)
    
    train_dir = dataset_root / "train"
    val_dir = dataset_root / "validation"
    
    if not all(d.exists() for d in [train_dir, val_dir]):
        raise ValueError("Missing train or validation directory")
    
    results = []
    
    if args.mode in ["backbones", "all"]:
        # Compare backbones at their native resolutions
        names = args.backbone or list(BACKBONE_CONFIGS)
        for name in names:
            config = BACKBONE_CONFIGS[name]
            try:
                result = train_and_evaluate(
                    name, config["fn"], train_dir, val_dir,
                    class_names, config["input_size"], args.batch_size, args.epochs, output_dir
                )
                results.append(result)
            except Exception as e:
                print(f"Failed {name}: {e}")
                results.append({'config': name, 'error': str(e)})
    
    if args.mode in ["resolutions", "all"]:
        # Resolution sweep for EfficientNet-B0
        for res in RESOLUTION_SWEEP:
            name = f"efficientnet_b0_{res}"
            try:
                result = train_and_evaluate(
                    name, EfficientNetB0, train_dir, val_dir,
                    class_names, res, args.batch_size, args.epochs, output_dir
                )
                results.append(result)
            except Exception as e:
                print(f"Failed {name}: {e}")
                results.append({'config': name, 'error': str(e)})
    
    # Save results
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    results_path = output_dir / f"comparison_results_{timestamp}.json"
    with results_path.open("w") as f:
        json.dump(results, f, indent=2)
    
    # Print summary table
    print(f"\n{'='*80}")
    print("COMPARISON SUMMARY")
    print(f"{'='*80}")
    print(f"{'Config':<25} {'Input':<6} {'Val Acc':<8} {'Val F1':<8} {'Time(s)':<8}")
    print("-" * 80)
    for r in results:
        if 'error' in r:
            print(f"{r['config']:<25} ERROR: {r['error']}")
        else:
            print(f"{r['config']:<25} {r['input_size']:<6} "
                  f"{r['val_metrics']['accuracy']:<8.4f} {r['val_metrics']['macro_f1']:<8.4f} "
                  f"{r['train_time_sec']:<8.1f}")
    
    completed = [result for result in results if "val_metrics" in result]
    if not completed:
        raise SystemExit(f"No experiment completed. See {results_path}")
    winner = max(completed, key=lambda item: item["val_metrics"]["macro_f1"])
    print(f"Validation macro F1 winner: {winner['config']}")
    print(f"\nResults saved to: {results_path}")


if __name__ == "__main__":
    main()