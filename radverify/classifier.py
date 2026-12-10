"""EfficientNet-B0 6-class fetal ultrasound plane classifier."""

from __future__ import annotations

import json
import os
from typing import Dict, List, Tuple, Optional

import numpy as np
import tensorflow as tf
from tensorflow.keras.models import Model

from .config import get_config, ModelConfig, PathsConfig


class FetalPlaneClassifier:
    """6-class EfficientNet-B0 classifier for fetal ultrasound standard planes.
    
    Class names match the trained model (from labels.json and class_thresholds.json):
    biometry_abdomen, biometry_femur, brain_cerebellum, brain_skull, brain_ventricles, heart_four_chamber_view
    """
    
    CLASS_NAMES = [
        "biometry_abdomen",
        "biometry_femur",
        "brain_cerebellum",
        "brain_skull",
        "brain_ventricles",
        "heart_four_chamber_view"
    ]
    
    CLASS_DISPLAY_NAMES = {
        "biometry_abdomen": "Abdomen",
        "biometry_femur": "Femur",
        "brain_cerebellum": "Cerebellum",
        "brain_skull": "Skull",
        "brain_ventricles": "Ventricles",
        "heart_four_chamber_view": "Four-Chamber View"
    }
    
    # Mapping from model class names to short names for verification engine
    CLASS_SHORT_NAMES = {
        "biometry_abdomen": "abdomen",
        "biometry_femur": "femur",
        "brain_cerebellum": "cerebellum",
        "brain_skull": "skull",
        "brain_ventricles": "ventricles",
        "heart_four_chamber_view": "four_chamber"
    }

    def __init__(self, config: Optional[ModelConfig] = None, paths: Optional[PathsConfig] = None):
        self.config = config or get_config().model
        self.paths = paths or get_config().paths
        self.model: Optional[Model] = None
        self.class_thresholds: Dict[str, float] = {}
        self._load_thresholds()
        self._load_weights()

    def _load_thresholds(self):
        """Load calibrated per-class thresholds."""
        thresholds_path = os.path.join(self.paths.model_dir, self.paths.thresholds_filename)
        if os.path.exists(thresholds_path):
            try:
                with open(thresholds_path, "r") as f:
                    data = json.load(f)
                for label, item in data.items():
                    if isinstance(item, dict) and "threshold" in item:
                        self.class_thresholds[label] = float(item["threshold"])
                    elif isinstance(item, (int, float)):
                        self.class_thresholds[label] = float(item)
            except Exception:
                pass

    def _load_weights(self):
        """Load the trained checkpoint including its preprocessing layers."""
        native_path = os.path.join(self.paths.model_dir, self.paths.model_filename)
        legacy_path = os.path.splitext(native_path)[0] + ".h5"
        for path in dict.fromkeys((native_path, legacy_path)):
            try:
                if not os.path.isfile(path):
                    continue
                with open(path, "rb") as handle:
                    if handle.read(44).startswith(b"version https://git-lfs.github.com/spec/v1"):
                        continue
                model = tf.keras.models.load_model(path, compile=False)
                if model.output_shape[-1] != len(self.CLASS_NAMES):
                    raise ValueError("Checkpoint output count differs from the legacy label order")
                self.model = model
                return
            except (OSError, ValueError):
                continue

    def preprocess_image(self, image: np.ndarray) -> np.ndarray:
        """Preprocess image for EfficientNet-B0 input."""
        # Resize to 224x224
        if image.shape[:2] != (self.config.input_resolution, self.config.input_resolution):
            import cv2
            image = cv2.resize(image, (self.config.input_resolution, self.config.input_resolution))
        
        # Ensure 3 channels
        if len(image.shape) == 2:
            image = np.stack([image] * 3, axis=-1)
        elif image.shape[2] == 1:
            image = np.repeat(image, 3, axis=2)
        elif image.shape[2] == 4:
            image = image[:, :, :3]
        
        # Normalize to [0, 1] then apply ImageNet normalization
        image = image.astype(np.float32) / 255.0
        
        # ImageNet mean/std
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        image = (image - mean) / std
        
        # Add batch dimension
        image = np.expand_dims(image, axis=0)
        return image

    def predict(self, image: np.ndarray) -> Dict[str, any]:
        """
        Run classification on a preprocessed image.
        
        Returns:
            Dict with:
            - predictions: dict of class_name -> probability
            - top_class: highest probability class
            - top_confidence: confidence of top class
            - all_confidences: array of all class probabilities
            - detected_structures: dict mapping class -> {present, confidence}
        """
        if self.model is None:
            return {"predictions": {}, "top_class": "unavailable", "top_confidence": 0.0,
                    "all_confidences": [], "detected_structures": {}}
        
        processed = self.preprocess_image(image)
        probs = self.model.predict(processed, verbose=0)[0]
        
        predictions = {name: float(prob) for name, prob in zip(self.CLASS_NAMES, probs)}
        top_idx = int(np.argmax(probs))
        top_class = self.CLASS_NAMES[top_idx]
        top_confidence = float(probs[top_idx])
        
        # Determine detected structures using calibrated thresholds
        detected_structures = {}
        for i, class_name in enumerate(self.CLASS_NAMES):
            conf = float(probs[i])
            threshold = self.class_thresholds.get(class_name, self.config.confidence_threshold)
            present = conf >= threshold
            detected_structures[class_name] = {
                "present": present,
                "confidence": round(conf, 3),
                "threshold_used": threshold
            }
        
        return {
            "predictions": predictions,
            "top_class": top_class,
            "top_confidence": top_confidence,
            "all_confidences": probs.tolist(),
            "detected_structures": detected_structures,
            "class_names": self.CLASS_NAMES
        }

    def predict_batch(self, images: np.ndarray) -> List[Dict]:
        """Run classification on a batch of images."""
        if self.model is None:
            return {"predictions": {}, "top_class": "unavailable", "top_confidence": 0.0,
                    "all_confidences": [], "detected_structures": {}}
        
        batch = np.stack([self.preprocess_image(img) for img in images])
        batch = np.squeeze(batch, axis=1)  # Remove extra dim from preprocess
        probs_batch = self.model.predict(batch, verbose=0)
        
        results = []
        for probs in probs_batch:
            predictions = {name: float(prob) for name, prob in zip(self.CLASS_NAMES, probs)}
            top_idx = int(np.argmax(probs))
            top_class = self.CLASS_NAMES[top_idx]
            top_confidence = float(probs[top_idx])
            
            detected_structures = {}
            for i, class_name in enumerate(self.CLASS_NAMES):
                conf = float(probs[i])
                threshold = self.class_thresholds.get(class_name, self.config.confidence_threshold)
                present = conf >= threshold
                detected_structures[class_name] = {
                    "present": present,
                    "confidence": round(conf, 3),
                    "threshold_used": threshold
                }
            
            results.append({
                "predictions": predictions,
                "top_class": top_class,
                "top_confidence": top_confidence,
                "all_confidences": probs.tolist(),
                "detected_structures": detected_structures,
                "class_names": self.CLASS_NAMES
            })
        
        return results


def get_classifier() -> FetalPlaneClassifier:
    """Get singleton classifier instance."""
    if not hasattr(get_classifier, "_instance"):
        get_classifier._instance = FetalPlaneClassifier()
    return get_classifier._instance