"""
Comprehensive label audit for brain classes (skull, ventricles, cerebellum).

This script:
1. Runs model predictions on all brain class images
2. Identifies high-confidence disagreements (potential mislabels)
3. Finds ambiguous images (low confidence, high entropy)
4. Creates review packages for manual relabeling
5. Outputs CSV with audit results

Usage:
  python scripts/audit_brain_labels.py \
    --dataset data/structure_dataset_core6_v1 \
    --model models/best_model.keras \
    --labels models/labels.json \
    --out logs/brain_label_audit
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
from pathlib import Path

import numpy as np
import tensorflow as tf


BRAIN_CLASSES = ["brain_skull", "brain_ventricles", "brain_cerebellum"]


def load_model_and_labels(model_path: Path, labels_path: Path):
    model = tf.keras.models.load_model(model_path, compile=False)
    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    return model, labels


def preprocess_image(path: Path, img_size: int = 224) -> tf.Tensor:
    img = tf.io.decode_image(tf.io.read_file(str(path)), channels=3, expand_animations=False)
    img = tf.image.resize(img, [img_size, img_size])
    img = tf.cast(img, tf.float32) / 255.0
    # ImageNet normalization
    mean = tf.constant([0.485, 0.456, 0.406], dtype=tf.float32)
    std = tf.constant([0.229, 0.224, 0.225], dtype=tf.float32)
    img = (img - mean) / std
    return img


def predict_batch(model, paths: list[Path], batch_size: int = 32):
    """Run predictions on a list of image paths."""
    all_probs = []
    for i in range(0, len(paths), batch_size):
        batch_paths = paths[i:i + batch_size]
        batch = tf.stack([preprocess_image(p) for p in batch_paths])
        probs = model.predict(batch, verbose=0)
        all_probs.append(probs)
    return np.vstack(all_probs) if all_probs else np.array([])


def compute_entropy(probs: np.ndarray) -> np.ndarray:
    """Compute prediction entropy (higher = more uncertain)."""
    eps = 1e-8
    return -np.sum(probs * np.log(probs + eps), axis=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True, help="Dataset root with train/val/test splits")
    ap.add_argument("--model", default="models/best_model.keras")
    ap.add_argument("--labels", default="models/labels.json")
    ap.add_argument("--split", default="train", choices=["train", "validation", "test", "all"])
    ap.add_argument("--out", default="logs/brain_label_audit")
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--high-conf-thresh", type=float, default=0.8, help="Threshold for high-confidence disagreement")
    ap.add_argument("--ambiguity-thresh", type=float, default=1.0, help="Entropy threshold for ambiguous images")
    args = ap.parse_args()

    dataset_root = Path(args.dataset)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    model, labels = load_model_and_labels(Path(args.model), Path(args.labels))
    
    # Get brain class indices
    brain_indices = {cls: labels.index(cls) for cls in BRAIN_CLASSES if cls in labels}
    print(f"Brain classes: {brain_indices}")

    splits = ["train", "validation", "test"] if args.split == "all" else [args.split]
    
    all_records = []
    
    for split in splits:
        split_dir = dataset_root / split
        if not split_dir.exists():
            print(f"Split not found: {split_dir}")
            continue
        
        # Collect brain class images
        brain_paths = []
        brain_gt = []
        
        for cls_name, cls_idx in brain_indices.items():
            cls_dir = split_dir / cls_name
            if not cls_dir.exists():
                continue
            for img_path in cls_dir.iterdir():
                if img_path.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp"}:
                    brain_paths.append(img_path)
                    brain_gt.append(cls_idx)
        
        if not brain_paths:
            print(f"No brain images found in {split}")
            continue
        
        print(f"\n{split}: {len(brain_paths)} brain images")
        
        # Predict
        probs = predict_batch(model, brain_paths, args.batch_size)
        preds = np.argmax(probs, axis=1)
        max_probs = np.max(probs, axis=1)
        entropy = compute_entropy(probs)
        
        # Brain-specific probabilities
        brain_probs = probs[:, list(brain_indices.values())]
        brain_pred_idx = np.argmax(brain_probs, axis=1)
        brain_pred = [list(brain_indices.keys())[i] for i in brain_pred_idx]
        brain_max_prob = np.max(brain_probs, axis=1)
        
        for i, (path, gt_idx) in enumerate(zip(brain_paths, brain_gt)):
            gt_label = labels[gt_idx]
            pred_label = labels[preds[i]]
            pred_conf = float(max_probs[i])
            brain_pred_l = brain_pred[i]
            brain_conf = float(brain_max_prob[i])
            ent = float(entropy[i])
            
            is_error = gt_label != pred_label
            is_high_conf_error = is_error and pred_conf >= args.high_conf_thresh
            is_ambiguous = ent >= args.ambiguity_thresh
            
            # Check if confused with another brain class
            brain_confusion = gt_label in BRAIN_CLASSES and brain_pred_l != gt_label
            
            all_records.append({
                "split": split,
                "file": str(path),
                "basename": path.name,
                "gt_label": gt_label,
                "pred_label": pred_label,
                "pred_confidence": round(pred_conf, 6),
                "brain_pred_label": brain_pred_l,
                "brain_confidence": round(brain_conf, 6),
                "entropy": round(ent, 6),
                "is_error": int(is_error),
                "is_high_conf_error": int(is_high_conf_error),
                "is_ambiguous": int(is_ambiguous),
                "brain_confusion": int(brain_confusion),
            })
    
    # Write full CSV
    csv_path = out_dir / f"brain_audit_{args.split}.csv"
    fieldnames = [
        "split", "file", "basename", "gt_label", "pred_label", "pred_confidence",
        "brain_pred_label", "brain_confidence", "entropy",
        "is_error", "is_high_conf_error", "is_ambiguous", "brain_confusion"
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_records)
    
    # Create review sets
    high_conf_errors = [r for r in all_records if r["is_high_conf_error"]]
    ambiguous = [r for r in all_records if r["is_ambiguous"]]
    brain_confused = [r for r in all_records if r["brain_confusion"]]
    
    print(f"\n=== Audit Summary ===")
    print(f"Total brain images: {len(all_records)}")
    print(f"Errors: {sum(r['is_error'] for r in all_records)}")
    print(f"High-confidence errors (>={args.high_conf_thresh}): {len(high_conf_errors)}")
    print(f"Ambiguous (entropy>={args.ambiguity_thresh}): {len(ambiguous)}")
    print(f"Brain-class confusion: {len(brain_confused)}")
    
    # Copy high-confidence errors for review
    review_dir = out_dir / "review_high_conf_errors"
    review_dir.mkdir(exist_ok=True)
    for r in high_conf_errors:
        dst = review_dir / f"gt_{r['gt_label']}_pred_{r['pred_label']}" / r["basename"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(r["file"], dst)
    
    # Copy ambiguous for review
    ambig_dir = out_dir / "review_ambiguous"
    ambig_dir.mkdir(exist_ok=True)
    for r in ambiguous[:200]:  # Limit to top 200
        dst = ambig_dir / f"gt_{r['gt_label']}_ent_{r['entropy']:.2f}" / r["basename"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(r["file"], dst)
    
    # Confusion matrix for brain classes
    brain_records = [r for r in all_records if r["gt_label"] in BRAIN_CLASSES]
    if brain_records:
        cm = np.zeros((len(BRAIN_CLASSES), len(BRAIN_CLASSES)), dtype=int)
        cls_to_idx = {c: i for i, c in enumerate(BRAIN_CLASSES)}
        for r in brain_records:
            gt_idx = cls_to_idx.get(r["gt_label"])
            pred_idx = cls_to_idx.get(r["pred_label"])
            if gt_idx is not None and pred_idx is not None:
                cm[gt_idx, pred_idx] += 1
        
        print(f"\nBrain class confusion matrix:")
        print(f"  Classes: {BRAIN_CLASSES}")
        for i, row in enumerate(cm):
            print(f"  {BRAIN_CLASSES[i]}: {row.tolist()}")
        
        # Per-class accuracy
        for i, cls in enumerate(BRAIN_CLASSES):
            total = cm[i].sum()
            correct = cm[i, i]
            if total > 0:
                print(f"  {cls}: {correct}/{total} = {correct/total:.2%}")
    
    # Save summary JSON
    summary = {
        "dataset": str(dataset_root),
        "model": str(args.model),
        "splits_analyzed": splits,
        "total_brain_images": len(all_records),
        "errors": int(sum(r["is_error"] for r in all_records)),
        "high_conf_errors": len(high_conf_errors),
        "ambiguous": len(ambiguous),
        "brain_confusion": len(brain_confused),
        "brain_confusion_matrix": cm.tolist() if brain_records else None,
        "brain_classes": BRAIN_CLASSES,
        "csv": str(csv_path),
        "review_high_conf_dir": str(review_dir),
        "review_ambiguous_dir": str(ambig_dir),
    }
    (out_dir / "audit_summary.json").write_text(json.dumps(summary, indent=2))
    
    print(f"\nOutputs:")
    print(f"  CSV: {csv_path}")
    print(f"  Summary: {out_dir / 'audit_summary.json'}")
    print(f"  High-conf review: {review_dir}")
    print(f"  Ambiguous review: {ambig_dir}")


if __name__ == "__main__":
    main()