"""
Subsystem evaluation for RadVerify.

Measures each component independently:
1. Classifier accuracy (per-class, confusion matrix)
2. Biometry measurement error (mm difference vs ground truth)
3. NLP extraction accuracy (entity recognition, negation detection)
4. Verification agreement (CRS, agreement rate)

Usage:
  python scripts/evaluate_subsystems.py \
    --dataset data/structure_dataset_core6_v1_with_cal \
    --model models/best_model.keras \
    --reports data/reports_test.json \
    --output logs/subsystem_evaluation
"""

from __future__ import annotations

import argparse
import json
import csv
from pathlib import Path
from typing import Dict, List, Tuple, Any

import cv2
import numpy as np
import tensorflow as tf
from tensorflow.keras.preprocessing.image import ImageDataGenerator

from radverify.classifier import FetalPlaneClassifier
from radverify.biometry import BiometryExtractor
from radverify.nlp_parser import ClinicalReportParser
from radverify.verification import VerificationEngine
from radverify.enhancement import ImageEnhancer, ImagePreprocessor
from radverify.config import get_config


def load_model_and_labels(model_path: Path, labels_path: Path):
    model = tf.keras.models.load_model(model_path, compile=False)
    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    return model, labels


def preprocess_for_classifier(image: np.ndarray, target_size: int = 224) -> np.ndarray:
    """Preprocess image for classifier (ImageNet normalization)."""
    img = cv2.resize(image, (target_size, target_size), interpolation=cv2.INTER_AREA)
    if len(img.shape) == 2:
        img = np.stack([img] * 3, axis=-1)
    img = img.astype(np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    img = (img - mean) / std
    return img


def evaluate_classifier(model, dataset_root: Path, class_names: List[str], 
                        split: str = "test", batch_size: int = 32) -> Dict[str, Any]:
    """Evaluate classifier on dataset split."""
    split_dir = dataset_root / split
    if not split_dir.exists():
        return {"error": f"Split not found: {split_dir}"}
    
    IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    
    def preprocess_fn(img):
        img = tf.image.resize(img, [224, 224])
        img = tf.cast(img, tf.float32) / 255.0
        img = (img - IMAGENET_MEAN) / IMAGENET_STD
        return img
    
    datagen = ImageDataGenerator(preprocessing_function=preprocess_fn)
    generator = datagen.flow_from_directory(
        str(split_dir),
        target_size=(224, 224),
        batch_size=batch_size,
        class_mode="categorical",
        shuffle=False,
    )
    
    probs = model.predict(generator, verbose=1)
    y_pred = np.argmax(probs, axis=1)
    y_true = generator.classes
    class_indices = generator.class_indices
    idx_to_class = {v: k for k, v in class_indices.items()}
    
    # Confusion matrix
    n_classes = len(class_names)
    cm = np.zeros((n_classes, n_classes), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[t, p] += 1
    
    # Per-class metrics
    per_class = {}
    for i, cls in enumerate(class_names):
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn = cm[i, :].sum() - tp
        pr = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rc = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * pr * rc / (pr + rc) if (pr + rc) > 0 else 0.0
        per_class[cls] = {
            "precision": round(pr, 4),
            "recall": round(rc, 4),
            "f1": round(f1, 4),
            "support": int(cm[i].sum()),
        }
    
    # Top-k accuracy
    top1_acc = float(np.mean(y_true == y_pred))
    top3_acc = float(np.mean([t in np.argsort(probs[i])[-3:] for i, t in enumerate(y_true)]))
    top5_acc = float(np.mean([t in np.argsort(probs[i])[-5:] for i, t in enumerate(y_true)]))
    
    return {
        "split": split,
        "samples": int(len(y_true)),
        "top1_accuracy": round(top1_acc, 4),
        "top3_accuracy": round(top3_acc, 4),
        "top5_accuracy": round(top5_acc, 4),
        "macro_f1": round(float(np.mean([m['f1'] for m in per_class.values()])), 4),
        "per_class": per_class,
        "confusion_matrix": cm.tolist(),
    }


def evaluate_biometry(dataset_root: Path, split: str = "test", 
                      ground_truth_file: Path = None) -> Dict[str, Any]:
    """Evaluate biometry measurements against ground truth."""
    # This requires ground truth annotations for measurements
    # For now, return placeholder - would need annotated dataset
    return {
        "split": split,
        "note": "Requires ground truth measurement annotations",
        "measurements_evaluated": ["BPD", "HC", "AC", "FL"],
        "metrics": {
            "mean_absolute_error_mm": {},
            "mean_relative_error_pct": {},
            "within_tolerance_rate": {},
        }
    }


def evaluate_nlp(reports_file: Path) -> Dict[str, Any]:
    """Evaluate NLP parser on annotated reports."""
    if not reports_file.exists():
        return {"error": f"Reports file not found: {reports_file}"}
    
    with open(reports_file) as f:
        data = json.load(f)
    
    parser = ClinicalReportParser()
    
    # Expected format: list of {"text": "...", "entities": [{"label": "...", "text": "...", "negated": bool}]}
    total_entities = 0
    correct_entities = 0
    correct_negation = 0
    total_negation = 0
    
    for item in data:
        text = item["text"]
        expected_entities = item.get("entities", [])
        parsed = parser.parse(text)
        
        # Extract found entities
        found_entities = []
        for cat, findings in parsed["structures"].items():
            for kw, finding in findings.items():
                if finding.get("mentioned"):
                    found_entities.append({
                        "label": cat,
                        "text": kw,
                        "negated": finding.get("negated", False),
                    })
        
        for cat, findings in parsed["measurements"].items():
            for kw, finding in findings.items():
                if finding.get("mentioned"):
                    found_entities.append({
                        "label": cat,
                        "text": kw,
                        "negated": finding.get("negated", False),
                    })
        
        # Match entities (simple string matching for now)
        for exp in expected_entities:
            total_entities += 1
            for found in found_entities:
                if exp["label"] == found["label"] and exp["text"].lower() in found["text"].lower():
                    correct_entities += 1
                    if "negated" in exp:
                        total_negation += 1
                        if exp["negated"] == found["negated"]:
                            correct_negation += 1
                    break
    
    entity_f1 = 2 * correct_entities / (total_entities + len(found_entities)) if (total_entities + len(found_entities)) > 0 else 0
    negation_acc = correct_negation / total_negation if total_negation > 0 else 0
    
    return {
        "total_reports": len(data),
        "total_expected_entities": total_entities,
        "total_found_entities": len(found_entities),
        "entity_precision": round(correct_entities / len(found_entities), 4) if found_entities else 0,
        "entity_recall": round(correct_entities / total_entities, 4) if total_entities else 0,
        "entity_f1": round(entity_f1, 4),
        "negation_accuracy": round(negation_acc, 4),
        "negation_samples": total_negation,
    }


def evaluate_verification(dataset_root: Path, reports_file: Path, 
                          model_path: Path, labels_path: Path,
                          split: str = "test") -> Dict[str, Any]:
    """Evaluate full verification pipeline on paired image-report data."""
    # This requires paired image-report ground truth
    # For now, return placeholder
    return {
        "split": split,
        "note": "Requires paired image-report dataset with ground truth discrepancies",
        "metrics": {
            "crs_accuracy": 0.0,
            "agreement_rate": 0.0,
            "discrepancy_detection_f1": 0.0,
        }
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", required=True, help="Dataset root with train/cal/val/test splits")
    parser.add_argument("--model", default="models/best_model.keras")
    parser.add_argument("--labels", default="models/labels.json")
    parser.add_argument("--reports", default="data/reports_test.json", help="Annotated reports for NLP eval")
    parser.add_argument("--split", default="test", choices=["train", "validation", "test", "calibration"])
    parser.add_argument("--output", default="logs/subsystem_evaluation")
    args = parser.parse_args()
    
    dataset_root = Path(args.dataset)
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    model, class_names = load_model_and_labels(Path(args.model), Path(args.labels))
    
    print("=" * 60)
    print("SUBSYSTEM EVALUATION")
    print("=" * 60)
    
    # 1. Classifier Evaluation
    print("\n1. Evaluating Classifier...")
    classifier_results = evaluate_classifier(model, dataset_root, class_names, args.split)
    print(f"   Top-1 Accuracy: {classifier_results.get('top1_accuracy', 'N/A')}")
    print(f"   Macro F1: {classifier_results.get('macro_f1', 'N/A')}")
    
    # 2. Biometry Evaluation
    print("\n2. Evaluating Biometry...")
    biometry_results = evaluate_biometry(dataset_root, args.split)
    print(f"   {biometry_results.get('note', 'Done')}")
    
    # 3. NLP Evaluation
    print("\n3. Evaluating NLP Parser...")
    nlp_results = evaluate_nlp(Path(args.reports))
    print(f"   Entity F1: {nlp_results.get('entity_f1', 'N/A')}")
    print(f"   Negation Accuracy: {nlp_results.get('negation_accuracy', 'N/A')}")
    
    # 4. Verification Evaluation
    print("\n4. Evaluating Verification Pipeline...")
    verification_results = evaluate_verification(dataset_root, Path(args.reports), 
                                                  Path(args.model), Path(args.labels), args.split)
    print(f"   {verification_results.get('note', 'Done')}")
    
    # Save all results
    all_results = {
        "dataset": str(dataset_root),
        "model": str(args.model),
        "split": args.split,
        "classifier": classifier_results,
        "biometry": biometry_results,
        "nlp": nlp_results,
        "verification": verification_results,
    }
    
    output_file = output_dir / f"subsystem_eval_{args.split}.json"
    with output_file.open("w") as f:
        json.dump(all_results, f, indent=2)
    
    print(f"\nResults saved to: {output_file}")
    
    # Also save classifier confusion matrix as CSV for easy viewing
    if "confusion_matrix" in classifier_results:
        cm = np.array(classifier_results["confusion_matrix"])
        csv_path = output_dir / f"confusion_matrix_{args.split}.csv"
        with csv_path.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([""] + class_names)
            for i, row in enumerate(cm):
                writer.writerow([class_names[i]] + row.tolist())
        print(f"Confusion matrix saved to: {csv_path}")


if __name__ == "__main__":
    main()