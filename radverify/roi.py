"""
ROI detection and segmentation for fetal ultrasound images.

This module provides:
1. Traditional CV-based ROI detection (contour-based, edge-based)
2. U-Net segmentation model integration (when available)
3. Automatic cropping to fetal anatomy region
4. Integration with classification pipeline
"""

from __future__ import annotations

import cv2
import numpy as np
from dataclasses import dataclass
from typing import Optional, Tuple, List
from pathlib import Path


@dataclass
class ROIDetectionResult:
    """Result of ROI detection."""
    bbox: Tuple[int, int, int, int]  # x, y, w, h
    confidence: float
    method: str
    mask: Optional[np.ndarray] = None


class TraditionalROIDetector:
    """CV-based ROI detection for fetal ultrasound."""
    
    def __init__(
        self,
        min_area_ratio: float = 0.02,
        max_area_ratio: float = 0.8,
        aspect_ratio_range: Tuple[float, float] = (0.3, 3.0),
        morph_kernel_size: int = 15,
    ):
        self.min_area_ratio = min_area_ratio
        self.max_area_ratio = max_area_ratio
        self.aspect_ratio_range = aspect_ratio_range
        self.morph_kernel_size = morph_kernel_size
    
    def detect(self, image: np.ndarray) -> ROIDetectionResult:
        """Detect ROI using edge detection and contour analysis."""
        h, w = image.shape[:2]
        img_area = h * w
        
        # Convert to grayscale if needed
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        else:
            gray = image.copy()
        
        # Apply CLAHE for better contrast
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        
        # Gaussian blur
        blurred = cv2.GaussianBlur(enhanced, (5, 5), 0)
        
        # Edge detection
        edges = cv2.Canny(blurred, 30, 100)
        
        # Morphological closing to connect edges
        kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (self.morph_kernel_size, self.morph_kernel_size)
        )
        closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
        
        # Find contours
        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return ROIDetectionResult((0, 0, w, h), 0.0, "traditional_fallback")
        
        # Filter contours by area and aspect ratio
        valid_contours = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            area_ratio = area / img_area
            
            if area_ratio < self.min_area_ratio or area_ratio > self.max_area_ratio:
                continue
            
            x, y, cw, ch = cv2.boundingRect(cnt)
            aspect_ratio = cw / ch if ch > 0 else 0
            
            if not (self.aspect_ratio_range[0] <= aspect_ratio <= self.aspect_ratio_range[1]):
                continue
            
            # Compute contour solidity (area / convex hull area)
            hull = cv2.convexHull(cnt)
            hull_area = cv2.contourArea(hull)
            solidity = area / hull_area if hull_area > 0 else 0
            
            valid_contours.append((cnt, area, solidity, (x, y, cw, ch)))
        
        if not valid_contours:
            return ROIDetectionResult((0, 0, w, h), 0.0, "traditional_fallback")
        
        # Select best contour (largest solidity * area)
        best = max(valid_contours, key=lambda x: x[1] * x[2])
        x, y, cw, ch = best[3]
        confidence = min(1.0, best[2] * (best[1] / img_area) * 10)
        
        return ROIDetectionResult(
            bbox=(x, y, cw, ch),
            confidence=confidence,
            method="traditional_contour",
        )
    
    def crop_to_roi(self, image: np.ndarray, roi: ROIDetectionResult, 
                    padding_ratio: float = 0.1) -> np.ndarray:
        """Crop image to ROI with padding."""
        h, w = image.shape[:2]
        x, y, cw, ch = roi.bbox
        
        # Add padding
        pad_x = int(cw * padding_ratio)
        pad_y = int(ch * padding_ratio)
        
        x1 = max(0, x - pad_x)
        y1 = max(0, y - pad_y)
        x2 = min(w, x + cw + pad_x)
        y2 = min(h, y + ch + pad_y)
        
        # Ensure minimum size
        if (x2 - x1) < 64 or (y2 - y1) < 64:
            # Fallback to center crop
            cx, cy = w // 2, h // 2
            size = min(w, h) // 2
            x1 = max(0, cx - size)
            y1 = max(0, cy - size)
            x2 = min(w, cx + size)
            y2 = min(h, cy + size)
        
        return image[y1:y2, x1:x2]


class UNetSegmenter:
    """U-Net based segmentation for fetal anatomy (placeholder for trained model)."""
    
    def __init__(self, model_path: Optional[str] = None):
        self.model = None
        self.model_path = model_path
        if model_path and Path(model_path).exists():
            self._load_model()
    
    def _load_model(self):
        """Load trained U-Net model."""
        try:
            import tensorflow as tf
            self.model = tf.keras.models.load_model(self.model_path, compile=False)
            print(f"Loaded U-Net segmenter from {self.model_path}")
        except Exception as e:
            print(f"Failed to load U-Net model: {e}")
            self.model = None
    
    def segment(self, image: np.ndarray) -> Optional[np.ndarray]:
        """Run segmentation and return binary mask."""
        if self.model is None:
            return None
        
        # Preprocess for U-Net (typically 256x256 or 512x512)
        input_size = (256, 256)
        h, w = image.shape[:2]
        
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        else:
            gray = image.copy()
        
        resized = cv2.resize(gray, input_size)
        normalized = resized.astype(np.float32) / 255.0
        input_tensor = np.expand_dims(normalized, axis=(0, -1))  # (1, H, W, 1)
        
        # Predict
        pred = self.model.predict(input_tensor, verbose=0)[0, :, :, 0]
        mask = (pred > 0.5).astype(np.uint8) * 255
        
        # Resize back to original
        mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)
        return mask
    
    def get_bbox_from_mask(self, mask: np.ndarray) -> Optional[Tuple[int, int, int, int]]:
        """Extract bounding box from segmentation mask."""
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return None
        
        # Get largest contour
        largest = max(contours, key=cv2.contourArea)
        return cv2.boundingRect(largest)


class HybridROIDetector:
    """Combines traditional CV and U-Net segmentation for robust ROI detection."""
    
    def __init__(
        self,
        unet_model_path: Optional[str] = None,
        use_unet: bool = True,
        fallback_to_traditional: bool = True,
    ):
        self.traditional = TraditionalROIDetector()
        self.unet = UNetSegmenter(unet_model_path) if use_unet else None
        self.fallback_to_traditional = fallback_to_traditional
    
    def detect(self, image: np.ndarray) -> ROIDetectionResult:
        """Detect ROI using best available method."""
        # Try U-Net first
        if self.unet and self.unet.model is not None:
            mask = self.unet.segment(image)
            if mask is not None:
                bbox = self.unet.get_bbox_from_mask(mask)
                if bbox:
                    x, y, w, h = bbox
                    # Confidence based on mask coverage
                    coverage = np.sum(mask > 0) / mask.size
                    return ROIDetectionResult(
                        bbox=(x, y, w, h),
                        confidence=min(1.0, coverage * 2),
                        method="unet_segmentation",
                        mask=mask,
                    )
        
        # Fallback to traditional
        if self.fallback_to_traditional:
            return self.traditional.detect(image)
        
        # Ultimate fallback: full image
        h, w = image.shape[:2]
        return ROIDetectionResult((0, 0, w, h), 0.0, "full_image_fallback")
    
    def crop_to_roi(self, image: np.ndarray, roi: ROIDetectionResult,
                    padding_ratio: float = 0.1, target_size: Optional[Tuple[int, int]] = None) -> np.ndarray:
        """Crop and optionally resize to target size."""
        cropped = self.traditional.crop_to_roi(image, roi, padding_ratio)
        
        if target_size:
            cropped = cv2.resize(cropped, target_size, interpolation=cv2.INTER_AREA)
        
        return cropped


def get_roi_detector(config: Optional[dict] = None) -> HybridROIDetector:
    """Factory function to get ROI detector instance."""
    cfg = config or {}
    return HybridROIDetector(
        unet_model_path=cfg.get("unet_model_path"),
        use_unet=cfg.get("use_unet", True),
        fallback_to_traditional=cfg.get("fallback_to_traditional", True),
    )


# Integration with existing preprocessing pipeline
def preprocess_with_roi(
    image: np.ndarray,
    roi_detector: Optional[HybridROIDetector] = None,
    target_size: Tuple[int, int] = (224, 224),
    padding_ratio: float = 0.15,
) -> Tuple[np.ndarray, ROIDetectionResult]:
    """
    Full preprocessing with ROI detection and cropping.
    
    Returns:
        Tuple of (preprocessed_image, roi_result)
    """
    if roi_detector is None:
        roi_detector = get_roi_detector()
    
    # Detect ROI
    roi = roi_detector.detect(image)
    
    # Crop to ROI
    cropped = roi_detector.crop_to_roi(
        image, roi, 
        padding_ratio=padding_ratio,
        target_size=target_size,
    )
    
    return cropped, roi