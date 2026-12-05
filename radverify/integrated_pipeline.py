"""End-to-end integrated verification pipeline."""

from __future__ import annotations

import time
import numpy as np
from typing import Dict, Any, List, Tuple, Optional
from dataclasses import dataclass, asdict
from datetime import datetime

from .config import get_config
from .enhancement import ImageEnhancer, ImagePreprocessor, get_enhancer, get_preprocessor
from .classifier import FetalPlaneClassifier, get_classifier
from .biometry import BiometryExtractor, get_biometry_extractor
from .nlp_parser import ClinicalReportParser, get_report_parser
from .verification import VerificationEngine, get_verification_engine, DiscrepancyType
from .models import VerificationBundle, AIFinding, ReportFindings, ComparisonOutcome, AIReportSnippet


@dataclass
class PipelineTiming:
    """Timing breakdown for pipeline stages."""
    enhancement_ms: float = 0.0
    classification_ms: float = 0.0
    biometry_ms: float = 0.0
    nlp_parsing_ms: float = 0.0
    verification_ms: float = 0.0
    total_ms: float = 0.0


class IntegratedPipeline:
    """Complete Raven AI verification pipeline."""
    
    def __init__(self, config=None):
        self.config = config or get_config()
        self.enhancer = get_enhancer()
        self.preprocessor = get_preprocessor()
        self.classifier = get_classifier()
        self.biometry = get_biometry_extractor()
        self.report_parser = get_report_parser()
        self.verification_engine = get_verification_engine()
        self.class_names = self.config.model.class_names
    
    def run(self, image: np.ndarray, report_text: str) -> Dict[str, Any]:
        """
        Run complete verification pipeline.
        
        Args:
            image: Input ultrasound image (RGB or grayscale)
            report_text: Clinical report text
            
        Returns:
            Complete verification results
        """
        start_total = time.perf_counter()
        timing = PipelineTiming()
        
        # Stage 1: Image Enhancement
        start = time.perf_counter()
        color_enhanced, gray_enhanced, enhancement_metadata = self.enhancer.enhance(image)
        timing.enhancement_ms = (time.perf_counter() - start) * 1000
        
        # Stage 2: Classification (uses color image)
        start = time.perf_counter()
        classification_result = self.classifier.predict(image)
        timing.classification_ms = (time.perf_counter() - start) * 1000
        
        # Stage 3: Biometry (uses grayscale image)
        start = time.perf_counter()
        biometry_result = self.biometry.measure(image)
        timing.biometry_ms = (time.perf_counter() - start) * 1000
        
        # Stage 4: NLP Parsing
        start = time.perf_counter()
        parsed_report = self.report_parser.parse(report_text)
        timing.nlp_parsing_ms = (time.perf_counter() - start) * 1000
        
        # Stage 5: Verification
        start = time.perf_counter()
        verification_result = self.verification_engine.verify(
            ai_classification=classification_result,
            ai_biometry=biometry_result,
            report_text=report_text,
            class_names=self.class_names
        )
        timing.verification_ms = (time.perf_counter() - start) * 1000
        
        timing.total_ms = (time.perf_counter() - start_total) * 1000
        
        # Build structured response
        return {
            'timestamp': datetime.now().isoformat(),
            'timing': asdict(timing),
            'classification': classification_result,
            'biometry': biometry_result,
            'parsed_report': parsed_report,
            'verification': verification_result,
            'enhancement_metadata': {
                'original_shape': enhancement_metadata.original_shape,
                'enhanced_shape': enhancement_metadata.enhanced_shape,
                'steps_applied': enhancement_metadata.steps_applied,
                'realesrgan_used': enhancement_metadata.realesrgan_used,
                'opencv_denoised': enhancement_metadata.opencv_denoised,
                'roi_bbox': enhancement_metadata.roi_bbox,
                'roi_confidence': enhancement_metadata.roi_confidence,
                'roi_method': enhancement_metadata.roi_method,
            }
        }
    
    def run_batch(self, images: List[np.ndarray], reports: List[str]) -> List[Dict[str, Any]]:
        """Run pipeline on multiple cases."""
        results = []
        for img, report in zip(images, reports):
            results.append(self.run(img, report))
        return results
    
    def to_verification_bundle(self, result: Dict[str, Any]) -> VerificationBundle:
        """Convert pipeline result to VerificationBundle for frontend compatibility."""
        verification = result['verification']
        classification = result['classification']
        biometry = result['biometry']
        parsed_report = result['parsed_report']
        
        # Create AI finding (using top classification)
        ai_finding = AIFinding(
            feature_name=classification['top_class'],
            detected=classification['top_confidence'] > 0.5,
            confidence=classification['top_confidence'],
            rationale=f"EfficientNet-B0 classification: {classification['top_class']}",
            status="present" if classification['top_confidence'] > 0.5 else "absent",
            summary=f"Detected {classification['top_class']} with {classification['top_confidence']:.1%} confidence"
        )
        
        category = self.classifier.CLASS_SHORT_NAMES.get(classification['top_class'], '')
        mentions = parsed_report['structures'].get(category, {})
        mention = next((item for item in mentions.values() if item.get('mentioned')), {})
        report_findings = ReportFindings(
            feature_name=classification['top_class'],
            mentioned=bool(mention),
            negated=bool(mention.get('negated')),
            context_snippet=None,
            status="mentioned" if mention else "not_mentioned",
        )

        # Create comparison outcome
        crs_decision = verification['crs']['decision']
        comparison = ComparisonOutcome(
            status="match" if crs_decision == "Consistent" else "omission",
            explanation=verification['crs']['formula']
        )
        
        # Create AI report snippet
        ai_report = AIReportSnippet(
            summary=f"AI detected {classification['top_class']} plane",
            confidence_statement=f"Confidence: {classification['top_confidence']:.1%}"
        )
        
        # Explanation
        explanation = (
            f"Clinical Reliability Score: {verification['crs']['crs']:.2f} "
            f"({crs_decision}). "
            f"Semantic similarity: {verification['semantic_similarity']:.2f}. "
            f"Agreement rate: {verification['agreement_rate']:.1%}. "
            f"Risk level: {verification['risk_level']}."
        )
        
        return VerificationBundle(
            preprocessed_image=None,  # Not serializable
            ai_finding=ai_finding,
            report_findings=report_findings,
            comparison=comparison,
            ai_report_snippet=ai_report,
            explanation=explanation,
            processing_notes=[f"Pipeline timing: {result['timing']['total_ms']:.1f}ms total"]
        )


def get_pipeline() -> IntegratedPipeline:
    """Get singleton pipeline instance."""
    if not hasattr(get_pipeline, "_instance"):
        get_pipeline._instance = IntegratedPipeline()
    return get_pipeline._instance