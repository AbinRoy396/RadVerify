"""
AI Analyzer Module
Extracts visual findings from preprocessed pregnancy ultrasound scans.
Uses deep learning for fetal structure classification and computer vision for measurements.
"""

import numpy as np
import cv2
from typing import Dict, Any, List
import warnings
import os
import json
import hashlib

warnings.filterwarnings('ignore')


class AIAnalyzer:
    """Analyzes ultrasound images to detect fetal structures and measurements."""
    
    # Fetal structure categories
    FETAL_STRUCTURES = {
        'biometry': ['head', 'abdomen', 'femur'],
        'brain': ['skull', 'ventricles', 'cerebellum'],
        'face': ['profile', 'nasal_bone', 'lips'],
        'spine': ['vertebrae', 'skin_coverage'],
        'heart': ['four_chamber_view'],
        'organs': ['stomach', 'kidneys', 'bladder'],
        'limbs': ['arms', 'legs', 'hands', 'feet'],
        'maternal': ['placenta', 'amniotic_fluid', 'umbilical_cord']
    }
    
    def __init__(self, model_name: str = "efficientnet-b0", confidence_threshold: float = 0.8,
                 skip_model_init: bool = False):
        """
        Initialize AIAnalyzer.
        
        Args:
            model_name: Name of the model to use
            confidence_threshold: Minimum confidence for detections
        """
        self.model_name = model_name
        self.confidence_threshold = confidence_threshold
        self.model = None
        self.model_version = None
        
        # Initialize model (placeholder)
        if skip_model_init:
            self.model = "rule_based"
            self.model_type = "rule_based"
        else:
            self._init_model()
        
        # Initialize sub-modules
        self.labels = self._load_labels()
        self.class_thresholds = self._load_class_thresholds()

    def _load_labels(self) -> List[str]:
        labels_path = os.path.join("models", "labels.json")
        if not os.path.exists(labels_path):
            return []
        try:
            with open(labels_path, "r", encoding="utf-8") as f:
                labels = json.load(f)
            return labels if isinstance(labels, list) else []
        except Exception:
            return []

    def _load_model_path(self) -> str:
        config_path = os.path.join("config", "config.yaml")
        if os.path.exists(config_path):
            try:
                import yaml
                with open(config_path, "r", encoding="utf-8") as f:
                    cfg = yaml.safe_load(f) or {}
                model_cfg = cfg.get("ai_model", {})
                cfg_path = model_cfg.get("model_path")
                if cfg_path:
                    return cfg_path
            except Exception:
                pass
        if os.path.exists("models/best_model.keras"):
            return "models/best_model.keras"
        return "models/best_model.h5"

    def _load_class_thresholds(self) -> Dict[str, float]:
        metrics_path = os.path.join("models", "validation_metrics.json")
        if not os.path.exists(metrics_path):
            return {}
        try:
            with open(metrics_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            out = {}
            for label, item in (data.get("calibrated_thresholds") or {}).items():
                thr = float(item.get("threshold", self.confidence_threshold))
                out[label] = thr
            return out
        except Exception:
            return {}
    
    def _init_model(self):
        """Initialize the AI model."""
        try:
            import tensorflow as tf
            
            print(f"Initializing {self.model_name} model...")
            
            import os
            
            model_path = os.environ.get("RADVERIFY_MODEL_PATH", self._load_model_path())
            
            if os.path.isfile(model_path):
                with open(model_path, "rb") as checkpoint:
                    if checkpoint.read(44).startswith(b"version https://git-lfs.github.com/spec/v1"):
                        print("Ultrasound checkpoint is a Git LFS pointer. Model evidence is unavailable.")
                        self.model = "rule_based"
                        self.model_type = "rule_based"
                        return
                digest = hashlib.sha256()
                with open(model_path, "rb") as checkpoint:
                    for chunk in iter(lambda: checkpoint.read(1024 * 1024), b""):
                        digest.update(chunk)
                from modules.model_registry import records

                legacy = records()["legacy"]
                expected = os.getenv("RADVERIFY_MODEL_SHA256") or (
                    legacy["sha256"] if os.path.abspath(model_path) == os.path.abspath(legacy["checkpoint"]) else ""
                )
                if not expected or digest.hexdigest() != expected.lower():
                    raise ValueError("Ultrasound checkpoint checksum is untrusted")
                self.model = tf.keras.models.load_model(model_path, compile=False, safe_mode=True)
                self.model_version = digest.hexdigest()
                print("OK: Custom model loaded successfully")
                self.model_type = "custom_trained"
            else:
                self.model = "rule_based"
                self.model_type = "rule_based"

        except ImportError as e:
            print(f"WARN: TensorFlow not available: {e}")
            print("  Falling back to rule-based detection")
            self.model = "rule_based"
            self.model_type = "rule_based"
        except Exception as e:
            print(f"WARN: Model initialization failed: {e}")
            print("  Falling back to rule-based detection")
            self.model = "rule_based"
            self.model_type = "rule_based"
    
    def detect_structures(self, image: np.ndarray) -> Dict[str, Any]:
        """
        Detect fetal structures in the image using the loaded model.
        
        Args:
            image: Preprocessed ultrasound image
            
        Returns:
            Dictionary of detected structures with confidence scores
        """
        # If model is rule-based fallback
        if isinstance(self.model, str) or self.model is None:
            return self._rule_based_detection(image)
            
        try:
            
            # Prepare image for EfficientNet (224x224x3)
            height, width = self.model.input_shape[1:3]
            img_resized = cv2.resize(image, (width, height), interpolation=cv2.INTER_LINEAR)
            if len(img_resized.shape) == 2:
                img_resized = cv2.cvtColor(img_resized, cv2.COLOR_GRAY2RGB)
            elif img_resized.shape[2] == 1:
                img_resized = cv2.merge([img_resized, img_resized, img_resized])
                
            img_batch = np.expand_dims(img_resized, axis=0)

            # Run inference
            features = self.model.predict(img_batch, verbose=0)
            raw_scores = np.asarray(features[0], dtype=np.float32).reshape(-1)
            if raw_scores.size == 0 or not np.isfinite(raw_scores).all():
                raise ValueError("Model output has no feature dimensions")
            # Use model outputs directly when they are already probabilities (e.g., softmax).
            if np.all((raw_scores >= 0.0) & (raw_scores <= 1.0)):
                conf_scores = raw_scores
            else:
                # Fallback: normalize logits with softmax for stable class confidence scores.
                shifted = raw_scores - np.max(raw_scores)
                exp_scores = np.exp(shifted)
                denom = float(np.sum(exp_scores))
                conf_scores = exp_scores / denom if denom > 0 else np.zeros_like(raw_scores)
            
            # Extract confidence scores from features
            # In a real system, these would map to specific structure classes
            # Here we map feature values to our structure dictionary for demonstration
            structures_detected = {}
            feature_idx = 0
            feature_len = conf_scores.size
            if self.labels and len(self.labels) == feature_len:
                # For single-label softmax classifiers, a global threshold like 0.8 is too strict.
                # If no calibrated per-class thresholds exist, mark only the top class as present.
                softmax_like = bool(
                    np.all((conf_scores >= 0.0) & (conf_scores <= 1.0))
                    and abs(float(np.sum(conf_scores)) - 1.0) < 1e-2
                )
                has_calibrated_thresholds = bool(self.class_thresholds)
                multiclass_top1_threshold = max(
                    float(os.getenv("RADVERIFY_MULTICLASS_PRESENT_THRESHOLD", "0.25")),
                    1.5 / max(feature_len, 1),
                )
                top_idx = int(np.argmax(conf_scores)) if feature_len > 0 else -1
                use_top1_policy = softmax_like and not has_calibrated_thresholds

                for label in self.labels:
                    conf = float(conf_scores[feature_idx])
                    if "/" in label:
                        category, structure = label.split("/", 1)
                    elif ":" in label:
                        category, structure = label.split(":", 1)
                    elif "_" in label and label.split("_", 1)[0] in self.FETAL_STRUCTURES:
                        category, structure = label.split("_", 1)
                    else:
                        category, structure = "unknown", label
                    category_detections = structures_detected.setdefault(category, {})
                    threshold_key = f"{category}/{structure}"
                    threshold = self.class_thresholds.get(
                        threshold_key,
                        self.class_thresholds.get(structure, self.confidence_threshold)
                    )
                    if use_top1_policy:
                        present = (feature_idx == top_idx and conf >= multiclass_top1_threshold)
                    else:
                        present = conf > threshold
                    category_detections[structure] = {
                        'present': present,
                        'confidence': round(conf, 3)
                    }
                    feature_idx += 1
            else:
                return self._rule_based_detection(image)

            return structures_detected
            
        except Exception as e:
            print(f"Error during structure detection: {e}")
            return self._rule_based_detection(image)

    def segment_structures(self, image: np.ndarray) -> Dict[str, np.ndarray]:
        """
        Perform semantic segmentation to generate pixel-level masks.
        
        Args:
            image: Preprocessed ultrasound image
            
        Returns:
            Dictionary of masks (binary np.ndarrays) for various structures
        """
        # Convert to grayscale if needed
        if len(image.shape) == 3:
            if image.shape[2] == 1:
                gray = image[:, :, 0]
            else:
                gray = cv2.cvtColor((image * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
        else:
            gray = (image * 255).astype(np.uint8) if image.dtype != np.uint8 else image
            
        masks = {}
        
        # Advanced Thresholding (Otsu + Watershed style)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        _, thresh = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        # Morphological operations to clean up masks
        kernel = np.ones((3, 3), np.uint8)
        opening = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=2)
        # OpenCV uses dilate (not dilation)
        sure_bg = cv2.dilate(opening, kernel, iterations=3)
        
        # Find contours to isolate specific organs for masking
        contours, _ = cv2.findContours(sure_bg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contours = sorted(contours, key=cv2.contourArea, reverse=True)
        
        if len(contours) > 0:
            # Assuming largest contour is the most significant structure (Head or Abdomen)
            head_mask = np.zeros_like(gray)
            cv2.drawContours(head_mask, [contours[0]], -1, 255, -1)
            masks['head'] = head_mask
            
            if len(contours) > 1:
                abdomen_mask = np.zeros_like(gray)
                cv2.drawContours(abdomen_mask, [contours[1]], -1, 255, -1)
                masks['abdomen'] = abdomen_mask
                
            if len(contours) > 2:
                femur_mask = np.zeros_like(gray)
                cv2.drawContours(femur_mask, [contours[2]], -1, 255, -1)
                masks['femur'] = femur_mask
                
        return masks

    def _rule_based_detection(self, image: np.ndarray) -> Dict[str, Any]:
        """Fallback rule-based structure detection."""
        return {
            category: {
                name: {"present": False, "confidence": 0.0, "assessed": False}
                for name in names
            }
            for category, names in self.FETAL_STRUCTURES.items()
        }

    def measure_biometry(self, image, pixel_to_mm=None, *, masks=None, landmarks=None):
        from radverify.biometry import get_biometry_extractor

        return get_biometry_extractor().measure(
            image, pixel_to_mm, masks=masks, landmarks=landmarks
        )

    def assess_image_quality(self, image: np.ndarray) -> str:
        """
        Assess the quality of the ultrasound image using multiple metrics.
        
        Args:
            image: Input image
            
        Returns:
            Quality assessment ('excellent', 'good', 'fair', 'poor')
        """
        # Convert to grayscale if needed
        if len(image.shape) == 3:
            if image.shape[2] == 1:
                gray = image[:, :, 0]
            else:
                # Check if it's already grayscale but in 3 channels
                if np.all(image[:, :, 0] == image[:, :, 1]) and np.all(image[:, :, 0] == image[:, :, 2]):
                    gray = image[:, :, 0]
                else:
                    gray = cv2.cvtColor((image * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
        else:
            gray = (image * 255).astype(np.uint8) if image.dtype != np.uint8 else image
        
        # OpenCV quality operators are most stable on uint8 grayscale.
        if gray.dtype != np.uint8:
            if np.issubdtype(gray.dtype, np.floating):
                if gray.max() <= 1.0:
                    gray = np.clip(gray * 255.0, 0, 255).astype(np.uint8)
                else:
                    gray = np.clip(gray, 0, 255).astype(np.uint8)
            else:
                gray = np.clip(gray, 0, 255).astype(np.uint8)

        # 1. Sharpness (Laplacian variance)
        sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()
        
        # 2. Contrast (Standard deviation)
        contrast = np.std(gray)
        
        # 3. Brightness (Mean intensity)
        brightness = np.mean(gray)
        
        # 4. Noise estimation (Standard deviation in smooth regions)
        # Using a simple global approach for this demonstration
        noise = np.std(cv2.GaussianBlur(gray, (5, 5), 0) - gray)
        
        # Quality score calculation
        score = 0
        if sharpness > 400:
            score += 40
        elif sharpness > 200:
            score += 20
        
        if contrast > 40:
            score += 30
        elif contrast > 20:
            score += 15
        
        if 40 < brightness < 200:
            score += 20
        
        if noise < 10:
            score += 10
        elif noise < 20:
            score += 5
        
        # Map score to category
        if score >= 80:
            return 'excellent'
        elif score >= 60:
            return 'good'
        elif score >= 30:
            return 'fair'
        else:
            return 'poor'
    
    def estimate_gestational_age(self, biometry: Dict[str, Any]) -> Dict[str, Any]:
        """
        Estimate gestational age from biometric measurements.
        
        Args:
            biometry: Biometric measurements
            
        Returns:
            Gestational age estimation
        """
        # Extract measurements
        bpd = biometry.get('BPD', {}).get('value')
        fl = biometry.get('FL', {}).get('value')
        
        estimates = []
        
        if bpd:
            # Rough estimation: BPD in mm / 2.4 ≈ weeks
            weeks_bpd = bpd / 2.4
            estimates.append(weeks_bpd)
        
        if fl:
            # Rough estimation: FL in mm / 1.6 ≈ weeks
            weeks_fl = fl / 1.6
            estimates.append(weeks_fl)
        
        if estimates:
            avg_weeks = sum(estimates) / len(estimates)
            weeks = int(avg_weeks)
            days = int((avg_weeks - weeks) * 7)
            
            return {
                'weeks': weeks,
                'days': days,
                'total_weeks': round(avg_weeks, 1),
                'confidence': 'moderate' if len(estimates) >= 2 else 'low'
            }
        
        return {
            'weeks': None,
            'days': None,
            'total_weeks': None,
            'confidence': 'unknown'
        }
    
    def analyze(self, image: np.ndarray, *, original_image=None, pixel_to_mm=None) -> Dict[str, Any]:
        """
        Complete analysis pipeline.
        
        Args:
            image: Preprocessed ultrasound image
            
        Returns:
            Complete analysis results
        """
        # A uniform frame carries no spatial evidence for a plane prediction.
        usable = bool(np.isfinite(image).all() and np.any(np.ptp(image, axis=(0, 1)) > 0))
        structures = self.detect_structures(image) if usable else self._rule_based_detection(image)
        
        # Measure biometry
        biometry = self.measure_biometry(
            image if original_image is None else original_image, pixel_to_mm
        )
        
        # Assess quality
        quality = self.assess_image_quality(image)
        
        # Estimate gestational age
        gestational_age = self.estimate_gestational_age(biometry)
        
        return {
            'structures_detected': structures,
            'analysis_status': 'assessed' if usable and not isinstance(self.model, str) else 'insufficient_image_evidence',
            'biometry': biometry,
            'overall_quality': quality,
            'gestational_age_estimate': gestational_age,
            'model_used': self.model_name,
            'model_version': self.model_version,
            'evidence_schema': 'phase4',
            'confidence_threshold': self.confidence_threshold
        }
    
    def generate_visual_explanation(self, image: np.ndarray, masks: Dict[str, np.ndarray] = None) -> np.ndarray:
        """
        Generate a visual overlay showing AI detections on the original image.
        
        Args:
            image: Original ultrasound image
            masks: Dictionary of segmentation masks from segment_structures()
            
        Returns:
            Image with colored overlays showing detected structures
        """
        # Convert to RGB if grayscale
        if len(image.shape) == 2:
            overlay = cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)
        else:
            overlay = image.copy()
            
        # If no masks provided, generate them
        if masks is None:
            masks = self.segment_structures(image)
            
        # Color map for different structures
        colors = {
            'head': (0, 255, 0),      # Green
            'abdomen': (255, 0, 0),   # Blue
            'femur': (0, 0, 255)      # Red
        }
        
        # Blend masks with original image
        for structure, mask in masks.items():
            if structure in colors:
                color = colors[structure]
                # Create colored overlay
                colored_mask = np.zeros_like(overlay)
                colored_mask[mask > 0] = color
                # Blend with alpha=0.3
                overlay = cv2.addWeighted(overlay, 1.0, colored_mask, 0.3, 0)
                
                # Draw contour outline
                contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                cv2.drawContours(overlay, contours, -1, color, 2)
                
        return overlay
    
    def load_dicom(self, dicom_path: str) -> np.ndarray:
        """
        Load and convert DICOM file to numpy array.
        
        Args:
            dicom_path: Path to DICOM (.dcm) file
            
        Returns:
            Numpy array of the image
        """
        try:
            import pydicom
            try:
                from pydicom.pixels import apply_voi_lut
            except Exception:  # pragma: no cover - compatibility fallback
                from pydicom.pixel_data_handlers.util import apply_voi_lut
            
            # Read DICOM file
            dicom = pydicom.dcmread(dicom_path)
            
            # Extract pixel array
            image = dicom.pixel_array
            
            # Apply VOI LUT (window/level) if present
            image = apply_voi_lut(image, dicom)

            # Normalize to 0-255
            denom = float(image.max() - image.min())
            if denom > 0:
                image = ((image - image.min()) / denom * 255).astype(np.uint8)
            else:
                image = np.zeros_like(image, dtype=np.uint8)
            
            return image
        except Exception as e:
            print(f"Error loading DICOM: {e}")
            return None
