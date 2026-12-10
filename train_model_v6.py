"""
Model Training Script for RadVerify - v6

Fixes applied vs v5 (train_model.py), based on the confusion-matrix /
run-history audit (11 recorded v5 runs, best test accuracy 58.4%,
several runs regressing to 22-40%):

1. NO MORE DUPLICATE-OVERSAMPLING. v5 repeated minority-class files until
   every class hit the majority count, then augmented on top of the
   repeats. With classes as small as 66-177 raw images this collapses to
   memorizing a handful of augmented copies. v6 keeps every image unique
   and instead folds a per-class weight into the loss function itself.

2. MODEL SELECTION ON MACRO-F1, NOT VAL_ACCURACY. val_accuracy is
   dominated by your two easy, high-support classes (femur, heart) - a
   checkpoint can score well on val_accuracy while being nearly blind to
   the brain sub-planes. v6 computes true macro-F1 every epoch and
   checkpoints / early-stops on that instead.

3. FIXED SEEDS EVERYWHERE. The 25-58% accuracy swing across nominally
   similar v5 runs was impossible to diagnose because nothing was seeded.
   v6 seeds Python, NumPy, TF, and the tf.data shuffle so a given config
   is reproducible, and prints the seed used.

4. LARGER INPUT SIZE (configurable, default 300 instead of 224). Your
   config.yaml already upscales input images to 512px before enhancement;
   feeding EfficientNet at 224px throws most of that detail away, which
   plausibly matters most for the skull/cerebellum/ventricle distinction.

5. CONFIGURABLE FINE-TUNE DEPTH. v5 always unfroze exactly the last 80
   backbone layers. v6 makes this an env var so you can sweep it.

This script is deliberately generic: point it at ANY dataset root that has
train/validation/test subfolders of class-named subfolders, and it will
auto-detect the classes. That means you can run it unmodified on:
  - the original flat 6-class core6 dataset
  - a coarse 4-class dataset (brain / biometry_abdomen / biometry_femur /
    heart_four_chamber_view) built by build_hierarchical_dataset.py
  - a brain-only 3-class dataset (brain_skull / brain_cerebellum /
    brain_ventricles) built by the same script

Usage (same env-var interface as v5's train_model.py):
  RADVERIFY_DATASET_PATH=data/structure_dataset_core6_v2 \\
  RADVERIFY_OUTPUT_DIR=models_v6 \\
  RADVERIFY_BACKBONE=efficientnetb3 \\
  RADVERIFY_AUG_STRENGTH=strong \\
  RADVERIFY_IMG_SIZE=300 \\
  RADVERIFY_UNFREEZE_LAYERS=120 \\
  RADVERIFY_EPOCHS=60 \\
  python train_model_v6.py

Requires: tensorflow, scikit-learn (optional - falls back to a manual
macro-F1 implementation if sklearn isn't installed), pyyaml.
"""

import os
import json
import random
import shutil
from datetime import datetime, timezone

import numpy as np
import tensorflow as tf
from tensorflow.keras.applications import EfficientNetB0, EfficientNetB3
from tensorflow.keras.models import Model
from tensorflow.keras.layers import GlobalAveragePooling2D, Dense, Dropout, BatchNormalization
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.callbacks import Callback, ModelCheckpoint, EarlyStopping, ReduceLROnPlateau

try:
    from sklearn.metrics import f1_score
    _HAS_SKLEARN = True
except Exception:
    _HAS_SKLEARN = False


# ── reproducibility ──────────────────────────────────────────────────────────

def set_global_seed(seed: int):
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    np.random.seed(seed)
    tf.random.set_seed(seed)


# ── data pipeline (no duplication, class weights computed instead) ──────────

def scan_classes(directory):
    return sorted([
        d for d in os.listdir(directory)
        if os.path.isdir(os.path.join(directory, d))
        and any(f.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp'))
                for f in os.listdir(os.path.join(directory, d)))
    ])


def count_per_class(directory, class_names):
    counts = {}
    for c in class_names:
        cdir = os.path.join(directory, c)
        counts[c] = len([
            f for f in os.listdir(cdir)
            if f.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp'))
        ]) if os.path.isdir(cdir) else 0
    return counts


def compute_class_weights(counts, class_names):
    """Balanced class weights: total / (n_classes * count_i). No file duplication."""
    total = sum(counts.values())
    n = len(class_names)
    weights = []
    for c in class_names:
        cnt = max(1, counts[c])
        weights.append(total / (n * cnt))
    return np.array(weights, dtype=np.float32)


def make_tf_dataset(directory, class_names, img_size, batch_size,
                     augment=False, seed=42,
                     aug_strength="standard"):
    """Every image appears exactly once per epoch - no repetition."""
    paths, labels = [], []
    class_to_idx = {c: i for i, c in enumerate(class_names)}

    for cls in class_names:
        cls_dir = os.path.join(directory, cls)
        if not os.path.isdir(cls_dir):
            continue
        files = [os.path.join(cls_dir, f) for f in os.listdir(cls_dir)
                 if f.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp'))]
        paths.extend(files)
        labels.extend([class_to_idx[cls]] * len(files))

    paths_t = tf.constant(paths)
    labels_t = tf.constant(labels, dtype=tf.int32)
    n_classes = len(class_names)

    def load_and_preprocess(path, label):
        img = tf.io.read_file(path)
        img = tf.image.decode_image(img, channels=3, expand_animations=False)
        img = tf.image.resize(img, [img_size, img_size])
        img = tf.cast(img, tf.float32) / 255.0
        return img, tf.one_hot(label, n_classes)

    if aug_strength == "strong":
        translate = 0.12
        rotate = 0.08
        zoom = 0.15
        brightness = 0.15
        contrast_min, contrast_max = 0.8, 1.2
        noise_std = 0.02
    else:
        translate = 0.08
        rotate = 0.04
        zoom = 0.1
        brightness = 0.1
        contrast_min, contrast_max = 0.85, 1.15
        noise_std = 0.01

    augment_layers = tf.keras.Sequential([
        tf.keras.layers.RandomFlip("horizontal", seed=seed),
        tf.keras.layers.RandomTranslation(
            height_factor=translate,
            width_factor=translate,
            fill_mode="reflect",
            seed=seed,
        ),
        tf.keras.layers.RandomZoom(
            height_factor=(-zoom, zoom),
            width_factor=(-zoom, zoom),
            fill_mode="reflect",
            seed=seed,
        ),
        tf.keras.layers.RandomRotation(rotate, fill_mode="reflect", seed=seed),
    ])

    def augment_fn(img, label):
        img = augment_layers(img[tf.newaxis, ...], training=True)[0]
        img = tf.image.random_brightness(img, brightness)
        img = tf.image.random_contrast(img, contrast_min, contrast_max)
        noise = tf.random.normal(tf.shape(img), mean=0.0, stddev=noise_std, dtype=tf.float32)
        img = img + noise
        return tf.clip_by_value(img, 0.0, 1.0), label

    ds = tf.data.Dataset.from_tensor_slices((paths_t, labels_t))
    ds = ds.shuffle(max(1, len(paths)), reshuffle_each_iteration=True, seed=seed)
    ds = ds.map(load_and_preprocess, num_parallel_calls=tf.data.AUTOTUNE)
    if augment:
        ds = ds.map(augment_fn, num_parallel_calls=tf.data.AUTOTUNE)
    ds = ds.batch(batch_size).prefetch(tf.data.AUTOTUNE)
    return ds, len(paths), n_classes


# ── loss: focal loss with a per-class weight baked in (replaces duplication) ─

def weighted_focal_loss(class_weights, gamma=1.5, smooth=0.02):
    cw = tf.constant(class_weights, dtype=tf.float32)

    def loss_fn(y_true, y_pred):
        n_cls = tf.cast(tf.shape(y_true)[-1], tf.float32)
        y_true_s = y_true * (1.0 - smooth) + smooth / n_cls
        y_pred = tf.clip_by_value(y_pred, 1e-8, 1.0 - 1e-8)
        ce = -tf.reduce_sum(y_true_s * tf.math.log(y_pred), axis=-1)
        p_t = tf.reduce_sum(y_true * y_pred, axis=-1)
        w = tf.pow(1.0 - p_t, gamma)

        true_idx = tf.argmax(y_true, axis=-1)
        sample_w = tf.gather(cw, true_idx)

        return tf.reduce_mean(w * ce * sample_w)
    return loss_fn


# ── macro-F1 metric, injected into `logs` so ModelCheckpoint/EarlyStopping
#    can monitor it directly (Keras CallbackList passes the same `logs`
#    dict to every callback's on_epoch_end in list order, so this must be
#    added to the callbacks list BEFORE the checkpoint/early-stop callbacks) ─

def _macro_f1_manual(y_true, y_pred, n_classes):
    f1s = []
    for c in range(n_classes):
        tp = int(np.sum((y_pred == c) & (y_true == c)))
        fp = int(np.sum((y_pred == c) & (y_true != c)))
        fn = int(np.sum((y_pred != c) & (y_true == c)))
        pr = tp / (tp + fp) if (tp + fp) else 0.0
        rc = tp / (tp + fn) if (tp + fn) else 0.0
        f1s.append(2 * pr * rc / (pr + rc) if (pr + rc) else 0.0)
    return float(np.mean(f1s))


class MacroF1Logger(Callback):
    """Computes val macro-F1 (and worst-class recall) each epoch and injects
    them into `logs` as 'val_macro_f1' / 'val_worst_recall' so downstream
    callbacks (added after this one) can monitor them."""

    def __init__(self, val_ds, class_names):
        super().__init__()
        self.val_ds = val_ds
        self.class_names = class_names
        self.n_classes = len(class_names)

    def on_epoch_end(self, epoch, logs=None):
        logs = logs if logs is not None else {}
        y_true, y_pred = [], []
        for imgs, lbls in self.val_ds:
            probs = self.model.predict(imgs, verbose=0)
            y_true.extend(np.argmax(lbls.numpy(), axis=1))
            y_pred.extend(np.argmax(probs, axis=1))
        y_true = np.array(y_true)
        y_pred = np.array(y_pred)

        if _HAS_SKLEARN:
            macro_f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
        else:
            macro_f1 = _macro_f1_manual(y_true, y_pred, self.n_classes)

        recalls = []
        for c in range(self.n_classes):
            support = np.sum(y_true == c)
            if support == 0:
                continue
            recalls.append(np.sum((y_pred == c) & (y_true == c)) / support)
        worst_recall = float(min(recalls)) if recalls else 0.0

        logs["val_macro_f1"] = macro_f1
        logs["val_worst_recall"] = worst_recall
        print(f"  [epoch {epoch}] val_macro_f1={macro_f1:.4f}  val_worst_recall={worst_recall:.4f}")


# ── model ─────────────────────────────────────────────────────────────────

def build_model(num_classes, img_size, backbone_name):
    backbone_name = backbone_name.strip().lower()
    backbones = {
        "efficientnetb0": EfficientNetB0,
        "efficientnet-b0": EfficientNetB0,
        "b0": EfficientNetB0,
        "efficientnetb3": EfficientNetB3,
        "efficientnet-b3": EfficientNetB3,
        "b3": EfficientNetB3,
    }
    backbone_fn = backbones.get(backbone_name)
    if backbone_fn is None:
        raise ValueError(
            f"Unsupported RADVERIFY_BACKBONE='{backbone_name}'. "
            "Supported: efficientnetb0, efficientnetb3."
        )

    base = backbone_fn(weights='imagenet', include_top=False,
                       input_shape=(img_size, img_size, 3))
    base.trainable = False
    x = base.output
    x = GlobalAveragePooling2D()(x)
    x = BatchNormalization()(x)
    x = Dense(512, activation='relu')(x)
    x = Dropout(0.4)(x)
    x = BatchNormalization()(x)
    x = Dense(256, activation='relu')(x)
    x = Dropout(0.3)(x)
    out = Dense(num_classes, activation='softmax')(x)
    return Model(inputs=base.input, outputs=out), base


def evaluate_ds(model, ds, class_names):
    all_true, all_pred = [], []
    for imgs, lbls in ds:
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
        per_class[name] = {'precision': round(pr, 4), 'recall': round(rc, 4),
                            'f1': round(f1, 4), 'support': int(cm[i].sum())}

    acc = float(np.mean(all_true == all_pred)) if len(all_true) else 0.0
    macro_f1 = float(np.mean([m['f1'] for m in per_class.values()])) if per_class else 0.0
    return {'class_names': class_names, 'confusion_matrix': cm.tolist(),
            'per_class': per_class, 'macro_f1': round(macro_f1, 4),
            'accuracy': round(acc, 4), 'samples': int(len(all_true))}


def calibrate_thresholds(model, ds, class_names):
    y_true, y_prob = [], []
    for imgs, lbls in ds:
        preds = model.predict(imgs, verbose=0)
        y_true.extend(np.argmax(lbls.numpy(), axis=1))
        y_prob.extend(preds.tolist())
    y_true = np.array(y_true, dtype=np.int32)
    y_prob = np.array(y_prob, dtype=np.float32)

    out = {}
    if y_true.size == 0:
        return out
    grid = np.linspace(0.05, 0.95, 91)
    for i, name in enumerate(class_names):
        pos = (y_true == i).astype(np.int32)
        scores = y_prob[:, i]
        best = {'threshold': 0.5, 'f1': 0.0, 'precision': 0.0, 'recall': 0.0}
        for thr in grid:
            pred = (scores >= thr).astype(np.int32)
            tp = int(np.sum((pred == 1) & (pos == 1)))
            fp = int(np.sum((pred == 1) & (pos == 0)))
            fn = int(np.sum((pred == 0) & (pos == 1)))
            precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
            if f1 > best['f1']:
                best = {'threshold': float(round(thr, 3)), 'f1': float(round(f1, 4)),
                         'precision': float(round(precision, 4)), 'recall': float(round(recall, 4))}
        out[name] = best
    return out


# ── main ─────────────────────────────────────────────────────────────────

def main():
    SEED = int(os.getenv("RADVERIFY_SEED", "42"))
    set_global_seed(SEED)

    DATASET_PATH = os.getenv("RADVERIFY_DATASET_PATH", "data/structure_dataset_core6_v2")
    TRAIN_DIR = os.path.join(DATASET_PATH, "train")
    VAL_DIR = os.path.join(DATASET_PATH, "validation")
    TEST_DIR = os.path.join(DATASET_PATH, "test")
    OUTPUT_DIR = os.getenv("RADVERIFY_OUTPUT_DIR", "models_v6")
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    IMG_SIZE = int(os.getenv("RADVERIFY_IMG_SIZE", "300"))
    BATCH_SIZE = int(os.getenv("RADVERIFY_BATCH_SIZE", "16"))
    EPOCHS = int(os.getenv("RADVERIFY_EPOCHS", "60"))
    UNFREEZE_LAYERS = int(os.getenv("RADVERIFY_UNFREEZE_LAYERS", "120"))
    PATIENCE = int(os.getenv("RADVERIFY_PATIENCE", "15"))
    BACKBONE = os.getenv("RADVERIFY_BACKBONE", "efficientnetb0").strip().lower()
    AUG_STRENGTH = os.getenv("RADVERIFY_AUG_STRENGTH", "standard").strip().lower()
    REQUIRE_GPU = os.getenv("RADVERIFY_REQUIRE_GPU", "0").strip() == "1"

    gpus = tf.config.list_physical_devices("GPU")
    print(
        f"Seed: {SEED} | Detected GPUs: {len(gpus)} | "
        f"Backbone: {BACKBONE} | Image size: {IMG_SIZE} | "
        f"Augmentation: {AUG_STRENGTH} | Unfreeze: {UNFREEZE_LAYERS} layers"
    )
    if REQUIRE_GPU and not gpus:
        raise RuntimeError("RADVERIFY_REQUIRE_GPU=1 but no GPU detected. Aborting.")
    if AUG_STRENGTH not in {"standard", "strong"}:
        raise ValueError("RADVERIFY_AUG_STRENGTH must be 'standard' or 'strong'.")

    class_names = scan_classes(TRAIN_DIR)
    print(f"Detected classes: {class_names}")
    counts = count_per_class(TRAIN_DIR, class_names)
    print(f"Raw train counts (no duplication in v6): {counts}")

    for c, n in counts.items():
        if n < 300:
            print(f"  WARNING: '{c}' has only {n} training images (<300). "
                  f"Class weighting helps but cannot substitute for real data; "
                  f"see docs/CORE6_V1_TO_V2_PLAN.md data gates.")

    class_weights = compute_class_weights(counts, class_names)
    print(f"Class weights: {dict(zip(class_names, class_weights.round(3)))}")

    train_ds, n_train, n_classes = make_tf_dataset(
        TRAIN_DIR, class_names, IMG_SIZE, BATCH_SIZE,
        augment=True, seed=SEED, aug_strength=AUG_STRENGTH)
    val_ds, n_val, _ = make_tf_dataset(
        VAL_DIR, class_names, IMG_SIZE, BATCH_SIZE, augment=False, seed=SEED)
    test_ds = None
    if os.path.isdir(TEST_DIR):
        test_ds, _, _ = make_tf_dataset(
            TEST_DIR, class_names, IMG_SIZE, BATCH_SIZE, augment=False, seed=SEED)

    steps_per_epoch = (n_train + BATCH_SIZE - 1) // BATCH_SIZE
    print(f"Train samples: {n_train} (unique, no repeats) | Val: {n_val}")

    model, base_model = build_model(n_classes, IMG_SIZE, BACKBONE)

    gamma = float(os.getenv("RADVERIFY_FOCAL_GAMMA", "1.5"))
    smooth = float(os.getenv("RADVERIFY_LABEL_SMOOTH", "0.02"))
    loss_fn = weighted_focal_loss(class_weights, gamma=gamma, smooth=smooth)

    callbacks_common = [
        MacroF1Logger(val_ds, class_names),  # MUST be first: injects val_macro_f1 into logs
        ModelCheckpoint(os.path.join(OUTPUT_DIR, 'best_model.keras'),
                         monitor='val_macro_f1', mode='max', save_best_only=True, verbose=1),
        ModelCheckpoint(os.path.join(OUTPUT_DIR, 'best_model.h5'),
                         monitor='val_macro_f1', mode='max', save_best_only=True, verbose=0),
        EarlyStopping(monitor='val_macro_f1', mode='max', patience=PATIENCE,
                       restore_best_weights=True, verbose=1, min_delta=0.003),
        ReduceLROnPlateau(monitor='val_loss', factor=0.5, patience=5, min_lr=1e-7, verbose=1),
    ]

    head_ep = max(1, int(EPOCHS * 0.35))
    ft_ep = max(1, EPOCHS - head_ep)
    print(f"Schedule: {head_ep} head epochs + {ft_ep} fine-tune epochs")

    base_model.trainable = False
    model.compile(optimizer=Adam(learning_rate=5e-4), loss=loss_fn,
                  metrics=['accuracy'])
    print("\n-- Phase 1: Training head --")
    h1 = model.fit(train_ds, validation_data=val_ds, epochs=head_ep,
                    steps_per_epoch=steps_per_epoch, callbacks=callbacks_common, verbose=1)

    base_model.trainable = True
    if UNFREEZE_LAYERS > 0:
        for layer in base_model.layers[:-UNFREEZE_LAYERS]:
            layer.trainable = False
    model.compile(optimizer=Adam(learning_rate=1e-5), loss=loss_fn,
                  metrics=['accuracy'])
    print(f"\n-- Phase 2: Fine-tuning top {UNFREEZE_LAYERS} layers --")
    h2 = model.fit(train_ds, validation_data=val_ds, epochs=head_ep + ft_ep,
                    initial_epoch=head_ep, steps_per_epoch=steps_per_epoch,
                    callbacks=callbacks_common, verbose=1)

    # labels
    with open(os.path.join(OUTPUT_DIR, 'labels.json'), 'w') as f:
        json.dump(class_names, f, indent=2)

    print("\nEvaluating best (macro-F1-selected) checkpoint...")
    val_metrics = evaluate_ds(model, val_ds, class_names)
    test_metrics = evaluate_ds(model, test_ds, class_names) if test_ds is not None else None
    thresholds = calibrate_thresholds(model, val_ds, class_names)

    metrics_bundle = {'validation': val_metrics, 'test': test_metrics,
                       'calibrated_thresholds': thresholds,
                       'training_config': {
                           'version': 'v6', 'seed': SEED, 'img_size': IMG_SIZE,
                           'backbone': BACKBONE, 'augmentation_strength': AUG_STRENGTH,
                           'unfreeze_layers': UNFREEZE_LAYERS, 'epochs': EPOCHS,
                           'batch_size': BATCH_SIZE, 'focal_gamma': gamma,
                           'label_smooth': smooth, 'class_weights': dict(zip(class_names, class_weights.tolist())),
                           'model_selection_metric': 'val_macro_f1',
                       }}
    with open(os.path.join(OUTPUT_DIR, 'validation_metrics.json'), 'w') as f:
        json.dump(metrics_bundle, f, indent=2)
    with open(os.path.join(OUTPUT_DIR, 'class_thresholds.json'), 'w') as f:
        json.dump(thresholds, f, indent=2)

    model.save(os.path.join(OUTPUT_DIR, 'final_model.keras'))

    ts = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
    arc_dir = os.path.join(OUTPUT_DIR, 'archive', ts)
    os.makedirs(arc_dir, exist_ok=True)
    for fn in ['best_model.keras', 'best_model.h5', 'labels.json',
               'validation_metrics.json', 'class_thresholds.json']:
        src = os.path.join(OUTPUT_DIR, fn)
        if os.path.exists(src):
            shutil.copy2(src, arc_dir)

    with open(os.path.join(OUTPUT_DIR, 'MODEL_CARD.md'), 'w') as f:
        f.write("# RadVerify Model Card (v6)\n\n")
        f.write(f"- Version: v6 (class-weighted loss, no duplication, macro-F1 model selection)\n")
        f.write(f"- Timestamp: {ts}\n- Seed: {SEED}\n- Backbone: {BACKBONE}\n")
        f.write(f"- Image size: {IMG_SIZE}\n- Augmentation strength: {AUG_STRENGTH}\n")
        f.write(f"- Classes: {class_names}\n")
        f.write(f"- Val Accuracy: {val_metrics['accuracy']*100:.1f}%\n")
        f.write(f"- Val Macro F1: {val_metrics['macro_f1']:.4f}\n")
        if test_metrics:
            f.write(f"- Test Accuracy: {test_metrics['accuracy']*100:.1f}%\n")
            f.write(f"- Test Macro F1: {test_metrics['macro_f1']:.4f}\n")

    print(f"\n{'='*50}\nOK: v6 training complete.")
    print(f"  Val Accuracy: {val_metrics['accuracy']*100:.1f}%  Macro F1: {val_metrics['macro_f1']:.4f}")
    if test_metrics:
        print(f"  Test Accuracy: {test_metrics['accuracy']*100:.1f}%  Macro F1: {test_metrics['macro_f1']:.4f}")
    print("  Per-class F1 (val):")
    for cls, m in val_metrics['per_class'].items():
        print(f"    {cls}: F1={m['f1']:.3f} (precision={m['precision']:.2f}, recall={m['recall']:.2f}, support={m['support']})")
    print(f"{'='*50}\n")


if __name__ == "__main__":
    main()
