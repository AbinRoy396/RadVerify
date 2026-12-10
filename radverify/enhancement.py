"""Image enhancement and preprocessing module."""

from __future__ import annotations

import cv2
import numpy as np
from typing import Tuple, Dict, Any, Optional
from dataclasses import dataclass

from .config import get_config, EnhancementConfig
from .roi import HybridROIDetector, ROIDetectionResult, get_roi_detector


@dataclass
class EnhancementMetadata:
    """Metadata about enhancement operations applied."""
    original_shape: Tuple[int, int]
    enhanced_shape: Tuple[int, int]
    steps_applied: list
    realesrgan_used: bool = False
    opencv_denoised: bool = False
    pixel_to_mm: Optional[float] = None
    roi_bbox: Optional[Tuple[int, int, int, int]] = None
    roi_confidence: float = 0.0
    roi_method: str = "none"


class ImageEnhancer:
    """Handles image enhancement for ultrasound images."""
    
    def __init__(self, config: Optional[EnhancementConfig] = None):
        self.config = config or get_config().enhancement
        self._realesrgan = None
        self._roi_detector = None
        if self.config.use_realesrgan:
            self._init_realesrgan()
        # Initialize ROI detector if enabled
        if getattr(self.config, 'use_roi_detection', False):
            self._roi_detector = get_roi_detector({
                'unet_model_path': getattr(self.config, 'roi_unet_path', None),
                'use_unet': getattr(self.config, 'roi_use_unet', True),
            })
    
    def _init_realesrgan(self):
        """Initialize Real-ESRGAN if available."""
        try:
            import torch
            from realesrgan import RealESRGANer
            from basicsr.archs.rrdbnet_arch import RRDBNet
            
            model_path = self.config.realesrgan_model_path or "weights/RealESRGAN_x4plus.pth"
            
            model = RRDBNet(
                num_in_ch=3, num_out_ch=3, 
                num_feat=64, num_block=23, num_grow_ch=32, scale=4
            )
            
            self._realesrgan = RealESRGANer(
                scale=4,
                model_path=model_path,
                model=model,
                tile=0,
                tile_pad=10,
                pre_pad=0,
                half=torch.cuda.is_available()
            )
            print("Real-ESRGAN initialized successfully")
        except Exception as e:
            print(f"Warning: Real-ESRGAN not available: {e}")
            self._realesrgan = None
            self.config.use_realesrgan = False
    
    def enhance(self, image: np.ndarray) -> Tuple[np.ndarray, np.ndarray, EnhancementMetadata]:
        """
        Apply enhancement pipeline to image.
        
        Returns:
            Tuple of (color_enhanced_image, gray_enhanced_image, metadata)
        """
        original_shape = image.shape[:2]
        steps = []
        enhanced = image.copy()
        
        # Real-ESRGAN super-resolution (optional)
        if self.config.use_realesrgan and self._realesrgan is not None:
            try:
                enhanced, _ = self._realesrgan.enhance(enhanced, outscale=1)
                steps.append('realesrgan_superres')
            except Exception as e:
                print(f"Real-ESRGAN enhancement failed: {e}")
        
        # OpenCV-based clarity pathway (default)
        # Resize if too large
        h, w = enhanced.shape[:2]
        max_dim = self.config.max_dimension
        if max(h, w) > max_dim:
            scale = max_dim / max(h, w)
            new_w, new_h = int(w * scale), int(h * scale)
            enhanced = cv2.resize(enhanced, (new_w, new_h), interpolation=cv2.INTER_AREA)
            steps.append(f'resize_{new_w}x{new_h}')
        
        # Denoise
        if self.config.opencv_denoise:
            kernel = self.config.gaussian_kernel_size
            enhanced = cv2.GaussianBlur(enhanced, (kernel, kernel), 0)
            steps.append(f'gaussian_blur_k{kernel}')
        
        # ROI Detection (optional, on color image)
        roi_result = None
        roi_bbox = None
        roi_confidence = 0.0
        roi_method = "none"
        
        if self._roi_detector is not None:
            roi_result = self._roi_detector.detect(enhanced)
            roi_bbox = roi_result.bbox
            roi_confidence = roi_result.confidence
            roi_method = roi_result.method
            steps.append(f'roi_{roi_method}')
            
            # Crop to ROI (preserves color)
            enhanced = self._roi_detector.crop_to_roi(enhanced, roi_result, padding_ratio=0.15)
        
        # Color version for classification (preserves RGB)
        color_enhanced = enhanced.copy()
        
        # Grayscale version for biometry/processing
        if len(enhanced.shape) == 3:
            if enhanced.shape[2] == 3:
                gray = cv2.cvtColor(enhanced, cv2.COLOR_RGB2GRAY)
            else:
                gray = enhanced[:, :, 0]
        else:
            gray = enhanced
        
        enhanced_shape = gray.shape[:2]
        
        metadata = EnhancementMetadata(
            original_shape=original_shape,
            enhanced_shape=enhanced_shape,
            steps_applied=steps,
            realesrgan_used=self.config.use_realesrgan and self._realesrgan is not None,
            opencv_denoised=self.config.opencv_denoise,
            roi_bbox=roi_bbox,
            roi_confidence=roi_confidence,
            roi_method=roi_method,
        )
        
        return color_enhanced, gray, metadata


class ImagePreprocessor:
    """Prepares enhanced images for model input."""
    
    def __init__(self, target_size: Tuple[int, int] = (224, 224), 
                 normalized_grid: int = 64):
        self.target_size = target_size
        self.normalized_grid = normalized_grid
    
    def preprocess_for_classifier(self, image: np.ndarray) -> np.ndarray:
        """Preprocess for EfficientNet-B0 classifier (224x224, RGB, ImageNet norm)."""
        # Resize
        if image.shape[:2] != self.target_size:
            image = cv2.resize(image, self.target_size, interpolation=cv2.INTER_AREA)
        
        # Ensure 3 channels
        if len(image.shape) == 2:
            image = np.stack([image] * 3, axis=-1)
        elif image.shape[2] == 1:
            image = np.repeat(image, 3, axis=2)
        
        # Normalize to [0, 1]
        image = image.astype(np.float32) / 255.0
        
        # ImageNet normalization
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        image = (image - mean) / std
        
        # Add batch dimension
        image = np.expand_dims(image, axis=0)
        return image
    
    def preprocess_for_biometry(self, image: np.ndarray) -> np.ndarray:
        """Preprocess for biometry (grayscale, normalized grid)."""
        if len(image.shape) == 3:
            if image.shape[2] == 3:
                image = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
            elif image.shape[2] == 1:
                image = image[:, :, 0]
        
        # Resize to normalized grid
        image = cv2.resize(image, (self.normalized_grid, self.normalized_grid), 
                          interpolation=cv2.INTER_AREA)
        
        # Normalize to [0, 1]
        image = image.astype(np.float32) / 255.0
        return image


def get_enhancer() -> ImageEnhancer:
    """Get singleton enhancer instance."""
    if not hasattr(get_enhancer, "_instance"):
        get_enhancer._instance = ImageEnhancer()
    return get_enhancer._instance


def get_preprocessor() -> ImagePreprocessor:
    """Get singleton preprocessor instance."""
    if not hasattr(get_preprocessor, "_instance"):
        config = get_config()
        get_preprocessor._instance = ImagePreprocessor(
            target_size=(config.model.input_resolution, config.model.input_resolution),
            normalized_grid=config.enhancement.normalized_grid
        )
    return get_preprocessor._instance