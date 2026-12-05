"""Unified configuration for RadVerify pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Dict, List, Optional
import os


@dataclass(frozen=True)
class ModelConfig:
    """Model architecture and inference settings."""
    classifier_backbone: str = "efficientnet_b0"
    input_resolution: int = 224
    num_classes: int = 6
    class_names: List[str] = field(default_factory=lambda: [
        "biometry_abdomen",
        "biometry_femur",
        "brain_cerebellum",
        "brain_skull",
        "brain_ventricles",
        "heart_four_chamber_view"
    ])
    confidence_threshold: float = 0.5
    use_calibrated_thresholds: bool = True


@dataclass(frozen=True)
class BiometryConfig:
    """Biometric measurement settings."""
    measurement_tolerances_mm: Dict[str, float] = field(default_factory=lambda: {
        "BPD": 2.0,
        "HC": 5.0,
        "AC": 5.0,
        "FL": 2.0
    })
    min_contour_area_head: int = 5000
    min_contour_area_abdomen: int = 3000
    min_contour_area_femur: int = 500
    max_contour_area_femur: int = 5000
    femur_aspect_ratio_min: float = 3.0
    head_aspect_ratio_range: tuple = (0.7, 0.95)
    abdomen_aspect_ratio_min: float = 0.85


@dataclass(frozen=True)
class NLPConfig:
    """NLP parsing settings."""
    spacy_model: str = "en_core_web_sm"
    negation_keywords: List[str] = field(default_factory=lambda: [
        "no", "not", "absent", "negative", "without", "unremarkable",
        "no evidence of", "fails to demonstrate", "does not show"
    ])
    uncertainty_keywords: List[str] = field(default_factory=lambda: [
        "possible", "probable", "likely", "suggests", "may indicate",
        "appears", "seems", "questionable", "uncertain"
    ])
    structure_keywords: Dict[str, List[str]] = field(default_factory=lambda: {
        "abdomen": ["abdomen", "abdominal"],
        "femur": ["femur", "femoral length", "fl"],
        "cerebellum": ["cerebellum", "cerebellar"],
        "skull": ["skull", "biparietal", "bpd", "head circumference", "hc"],
        "ventricles": ["ventricle", "ventricular"],
        "four_chamber": ["four chamber", "4 chamber", "four-chamber", "cardiac", "heart"]
    })
    biometry_keywords: Dict[str, List[str]] = field(default_factory=lambda: {
        "BPD": ["bpd", "biparietal diameter"],
        "HC": ["hc", "head circumference"],
        "AC": ["ac", "abdominal circumference"],
        "FL": ["fl", "femur length", "femoral length"]
    })


@dataclass(frozen=True)
class VerificationConfig:
    """Verification engine settings."""
    confidence_tiers: Dict[str, float] = field(default_factory=lambda: {
        "high": 0.8,
        "medium": 0.5,
        "low": 0.3
    })
    agreement_threshold_high: float = 0.85
    agreement_threshold_medium: float = 0.70


@dataclass(frozen=True)
class CRSConfig:
    """Clinical Reliability Score configuration."""
    alpha: float = 0.4   # Semantic similarity weight
    beta: float = 0.3    # Confidence weight
    gamma: float = 0.3   # Discrepancy penalty weight
    decision_threshold: float = 0.65
    # Weights sum to 1.0: alpha + beta + gamma = 1.0


@dataclass(frozen=True)
class EnhancementConfig:
    """Image enhancement settings."""
    use_realesrgan: bool = False
    realesrgan_model_path: Optional[str] = None
    opencv_denoise: bool = True
    gaussian_kernel_size: int = 5
    max_dimension: int = 1024
    normalized_grid: int = 64
    
    # ROI Detection settings
    use_roi_detection: bool = True
    roi_unet_path: Optional[str] = None
    roi_use_unet: bool = False  # Set to True when U-Net model is available


@dataclass(frozen=True)
class PathsConfig:
    """File system paths."""
    model_dir: str = "models"
    model_filename: str = "best_model.keras"
    labels_filename: str = "labels.json"
    thresholds_filename: str = "class_thresholds.json"
    validation_metrics_filename: str = "validation_metrics.json"


@dataclass
class RadVerifyConfig:
    """Master configuration container."""
    model: ModelConfig = field(default_factory=ModelConfig)
    biometry: BiometryConfig = field(default_factory=BiometryConfig)
    nlp: NLPConfig = field(default_factory=NLPConfig)
    verification: VerificationConfig = field(default_factory=VerificationConfig)
    crs: CRSConfig = field(default_factory=CRSConfig)
    enhancement: EnhancementConfig = field(default_factory=EnhancementConfig)
    paths: PathsConfig = field(default_factory=PathsConfig)

    @classmethod
    def from_env(cls) -> "RadVerifyConfig":
        """Create config with environment variable overrides."""
        config = cls()
        
        # Model overrides
        if os.getenv("RADVERIFY_MODEL_PATH"):
            config.paths = replace(config.paths, model_filename=os.getenv("RADVERIFY_MODEL_PATH"))
        if os.getenv("RADVERIFY_CONFIDENCE_THRESHOLD"):
            config.model = replace(config.model, confidence_threshold=float(os.getenv("RADVERIFY_CONFIDENCE_THRESHOLD")))
        
        # Enhancement overrides
        if os.getenv("RADVERIFY_USE_REALESRGAN", "0") == "1":
            config.enhancement = replace(config.enhancement, use_realesrgan=True)
        if os.getenv("RADVERIFY_REALESRGAN_PATH"):
            config.enhancement = replace(config.enhancement, realesrgan_model_path=os.getenv("RADVERIFY_REALESRGAN_PATH"))
        
        # CRS overrides
        if os.getenv("RADVERIFY_CRS_ALPHA"):
            config.crs = replace(config.crs, alpha=float(os.getenv("RADVERIFY_CRS_ALPHA")))
        if os.getenv("RADVERIFY_CRS_BETA"):
            config.crs = replace(config.crs, beta=float(os.getenv("RADVERIFY_CRS_BETA")))
        if os.getenv("RADVERIFY_CRS_GAMMA"):
            config.crs = replace(config.crs, gamma=float(os.getenv("RADVERIFY_CRS_GAMMA")))
        if os.getenv("RADVERIFY_CRS_THRESHOLD"):
            config.crs = replace(config.crs, decision_threshold=float(os.getenv("RADVERIFY_CRS_THRESHOLD")))
        
        return config


DEFAULT_CONFIG = RadVerifyConfig.from_env()


def get_config() -> RadVerifyConfig:
    """Get the global configuration instance."""
    return DEFAULT_CONFIG