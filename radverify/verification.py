"""Verification engine with semantic similarity, discrepancy detection, and CRS."""

from __future__ import annotations

import numpy as np
from typing import Dict, Any, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum

from .config import get_config, VerificationConfig, CRSConfig, BiometryConfig
from .nlp_parser import ClinicalReportParser


class DiscrepancyType(Enum):
    """Unified discrepancy taxonomy."""
    MATCH = "match"
    MISMATCH = "mismatch"
    OMISSION = "omission"
    OVERSTATEMENT = "overstatement"
    CONTRADICTION = "contradiction"
    NOT_ASSESSED = "not_assessed"
    MATCH_ABSENT = "match_absent"


@dataclass
class ComparisonResult:
    """Result of comparing a single finding."""
    finding_name: str
    status: DiscrepancyType
    ai_value: Any
    report_value: Any
    ai_confidence: float
    report_uncertainty: str
    severity: str
    details: Dict[str, Any]


class SemanticSimilarity:
    """Computes semantic similarity between image and report findings."""
    
    @staticmethod
    def cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Compute cosine similarity between two vectors."""
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return float(np.dot(vec1, vec2) / (norm1 * norm2))
    
    @staticmethod
    def normalized_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
        """
        Compute normalized semantic similarity S = (1 + cos) / 2.
        Range: [0, 1] where 1 = identical, 0 = opposite.
        """
        cos_sim = SemanticSimilarity.cosine_similarity(vec1, vec2)
        return (1.0 + cos_sim) / 2.0


class ClinicalReliabilityScore:
    """Computes Clinical Reliability Score: CRS = αS + βC - γE."""
    
    def __init__(self, config: Optional[CRSConfig] = None):
        self.config = config or get_config().crs
    
    def compute(self, 
                semantic_similarity: float,
                confidence_score: float,
                discrepancy_score: float) -> Dict[str, Any]:
        """
        Compute CRS and decision.
        
        Args:
            semantic_similarity: S in [0, 1] - image-report agreement
            confidence_score: C in [0, 1] - confidence in evidence
            discrepancy_score: E in [0, 1] - normalized discrepancy penalty
            
        Returns:
            Dict with CRS, decision, and component breakdown
        """
        alpha = self.config.alpha
        beta = self.config.beta
        gamma = self.config.gamma
        tau = self.config.decision_threshold
        
        # Validate weights sum to 1
        weight_sum = alpha + beta + gamma
        if abs(weight_sum - 1.0) > 1e-6:
            # Renormalize
            alpha, beta, gamma = alpha/weight_sum, beta/weight_sum, gamma/weight_sum
        
        crs = alpha * semantic_similarity + beta * confidence_score - gamma * discrepancy_score
        crs = np.clip(crs, 0.0, 1.0)
        
        decision = "Consistent" if crs >= tau else "Needs Verification"
        
        return {
            'crs': round(crs, 3),
            'decision': decision,
            'threshold': tau,
            'components': {
                'semantic_similarity': round(semantic_similarity, 3),
                'confidence_score': round(confidence_score, 3),
                'discrepancy_score': round(discrepancy_score, 3),
                'weights': {'alpha': alpha, 'beta': beta, 'gamma': gamma}
            },
            'formula': f'CRS = {alpha:.2f}×S + {beta:.2f}×C - {gamma:.2f}×E'
        }


class VerificationEngine:
    """Main verification engine combining all comparison logic."""
    
    def __init__(self, 
                 verification_config: Optional[VerificationConfig] = None,
                 crs_config: Optional[CRSConfig] = None,
                 biometry_config: Optional[BiometryConfig] = None):
        self.verification_config = verification_config or get_config().verification
        self.crs = ClinicalReliabilityScore(crs_config)
        self.biometry_config = biometry_config or get_config().biometry
        self.report_parser = ClinicalReportParser()
        self.similarity = SemanticSimilarity()
    
    def compare_measurements(self, 
                           ai_measurements: Dict[str, Any],
                           report_measurements: Dict[str, Any]) -> List[ComparisonResult]:
        """Compare biometric measurements between AI and report."""
        results = []
        tolerances = self.biometry_config.measurement_tolerances_mm
        
        for param in ['BPD', 'HC', 'AC', 'FL']:
            ai_data = ai_measurements.get(param, {})
            report_data = report_measurements.get(param, {})
            
            ai_value = ai_data.get('value')
            ai_conf = ai_data.get('confidence', 0.0)
            report_value = report_data.get('value')
            report_mentioned = report_data.get('mentioned', False)
            report_uncertainty = 'definite' if report_mentioned else 'not_mentioned'
            
            tolerance = tolerances.get(param, 2.0)
            
            if ai_value is not None and report_value is not None:
                diff = abs(ai_value - report_value)
                within_tol = diff <= tolerance
                
                if within_tol:
                    status = DiscrepancyType.MATCH
                    severity = 'low'
                else:
                    status = DiscrepancyType.MISMATCH
                    severity = 'high'
                
                results.append(ComparisonResult(
                    finding_name=param,
                    status=status,
                    ai_value=ai_value,
                    report_value=report_value,
                    ai_confidence=ai_conf,
                    report_uncertainty=report_uncertainty,
                    severity=severity,
                    details={'difference_mm': round(diff, 1), 'tolerance_mm': tolerance}
                ))
            
            elif ai_value is not None and not report_mentioned:
                results.append(ComparisonResult(
                    finding_name=param,
                    status=DiscrepancyType.OMISSION,
                    ai_value=ai_value,
                    report_value=None,
                    ai_confidence=ai_conf,
                    report_uncertainty='not_mentioned',
                    severity='medium',
                    details={'ai_value_mm': ai_value}
                ))
            
            elif ai_value is None and report_mentioned and report_value is not None:
                results.append(ComparisonResult(
                    finding_name=param,
                    status=DiscrepancyType.NOT_ASSESSED,
                    ai_value=None,
                    report_value=report_value,
                    ai_confidence=0.0,
                    report_uncertainty='definite',
                    severity='medium',
                    details={'report_value_mm': report_value}
                ))
            
            else:
                results.append(ComparisonResult(
                    finding_name=param,
                    status=DiscrepancyType.NOT_ASSESSED,
                    ai_value=None,
                    report_value=None,
                    ai_confidence=0.0,
                    report_uncertainty='not_mentioned',
                    severity='low',
                    details={}
                ))
        
        return results
    
    def compare_structures(self,
                         ai_structures: Dict[str, Any],
                         report_structures: Dict[str, Any],
                         class_names: List[str]) -> List[ComparisonResult]:
        """Compare anatomical structure findings."""
        results = []
        conf_tiers = self.verification_config.confidence_tiers
        high_thresh = conf_tiers['high']
        
        # Map classifier classes to report structure categories
        class_to_report = {
            'biometry_abdomen': 'abdomen',
            'biometry_femur': 'femur',
            'brain_cerebellum': 'cerebellum',
            'brain_skull': 'skull',
            'brain_ventricles': 'ventricles',
            'heart_four_chamber_view': 'four_chamber'
        }
        
        for class_name in class_names:
            ai_data = ai_structures.get(class_name, {})
            ai_present = ai_data.get('present', False)
            ai_conf = ai_data.get('confidence', 0.0)
            
            report_cat = class_to_report.get(class_name, class_name)
            report_cat_data = report_structures.get(report_cat, {})
            
            # Check if any keyword in this category was mentioned
            report_mentioned = False
            report_negated = False
            report_uncertainty = 'not_mentioned'
            
            for keyword, finding in report_cat_data.items():
                if finding.get('mentioned'):
                    report_mentioned = True
                    if finding.get('negated'):
                        report_negated = True
                    report_uncertainty = finding.get('uncertainty_level', 'definite')
                    break
            
            severity = 'low'
            if not ai_present or ai_conf < high_thresh or not report_mentioned or report_uncertainty != 'definite':
                status = DiscrepancyType.NOT_ASSESSED
            elif report_negated:
                status, severity = DiscrepancyType.CONTRADICTION, 'high'
            else:
                status = DiscrepancyType.MATCH

            results.append(ComparisonResult(
                finding_name=class_name,
                status=status,
                ai_value=ai_present,
                report_value=report_mentioned,
                ai_confidence=ai_conf,
                report_uncertainty=report_uncertainty,
                severity=severity,
                details={
                    'report_negated': report_negated,
                    'confidence_threshold_used': high_thresh
                }
            ))
        
        return results
    
    def compute_confidence_score(self, 
                                 measurement_results: List[ComparisonResult],
                                 structure_results: List[ComparisonResult]) -> float:
        """Compute aggregate confidence score C from all comparisons."""
        all_results = measurement_results + structure_results
        if not all_results:
            return 0.0
        
        # Weight by AI confidence for assessed items
        assessed = [r for r in all_results if r.status != DiscrepancyType.NOT_ASSESSED]
        if not assessed:
            return 0.5
        
        weighted_conf = sum(r.ai_confidence for r in assessed)
        return weighted_conf / len(assessed)
    
    def compute_discrepancy_score(self,
                                  measurement_results: List[ComparisonResult],
                                  structure_results: List[ComparisonResult]) -> float:
        """Compute normalized discrepancy score E in [0, 1]."""
        all_results = measurement_results + structure_results
        if not all_results:
            return 0.0
        
        assessed = [r for r in all_results if r.status != DiscrepancyType.NOT_ASSESSED]
        if not assessed:
            return 0.0
        
        # Penalty weights
        penalty = {
            DiscrepancyType.MATCH: 0.0,
            DiscrepancyType.MATCH_ABSENT: 0.0,
            DiscrepancyType.OMISSION: 0.5,
            DiscrepancyType.OVERSTATEMENT: 0.5,
            DiscrepancyType.MISMATCH: 1.0,
            DiscrepancyType.CONTRADICTION: 1.0,
            DiscrepancyType.NOT_ASSESSED: 0.0
        }
        
        total_penalty = sum(penalty.get(r.status, 0) for r in assessed)
        max_penalty = len(assessed) * 1.0
        
        return total_penalty / max_penalty if max_penalty > 0 else 0.0
    
    def verify(self,
               ai_classification: Dict[str, Any],
               ai_biometry: Dict[str, Any],
               report_text: str,
               class_names: List[str]) -> Dict[str, Any]:
        """
        Complete verification pipeline.
        
        Args:
            ai_classification: Output from FetalPlaneClassifier.predict()
            ai_biometry: Output from BiometryExtractor.measure()
            report_text: Raw clinical report text
            class_names: List of classifier class names
            
        Returns:
            Complete verification results with CRS and decision
        """
        # Parse report
        parsed_report = self.report_parser.parse(report_text)
        
        # Get AI structure detections
        ai_structures = ai_classification.get('detected_structures', {})
        
        # Compare measurements
        measurement_results = self.compare_measurements(
            ai_biometry, parsed_report['measurements']
        )
        
        # Compare structures
        structure_results = self.compare_structures(
            ai_structures, parsed_report['structures'], class_names
        )
        
        # Build finding vectors for semantic similarity
        ai_vector = np.array([
            ai_structures.get(name, {}).get('confidence', 0.0) 
            for name in class_names
        ], dtype=np.float32)
        
        report_vector = self.report_parser.get_finding_vector(parsed_report, class_names)
        
        # Compute semantic similarity
        semantic_sim = self.similarity.normalized_similarity(ai_vector, report_vector)
        
        # Compute confidence score
        confidence_score = self.compute_confidence_score(measurement_results, structure_results)
        
        # Compute discrepancy score
        discrepancy_score = self.compute_discrepancy_score(measurement_results, structure_results)
        
        # Compute CRS
        crs_result = self.crs.compute(semantic_sim, confidence_score, discrepancy_score)
        
        # Count discrepancies by type
        all_results = measurement_results + structure_results
        discrepancy_counts = {dt.value: 0 for dt in DiscrepancyType}
        for r in all_results:
            discrepancy_counts[r.status.value] += 1
        
        # Agreement rate (matches / assessed)
        assessed = [r for r in all_results if r.status != DiscrepancyType.NOT_ASSESSED]
        matches = sum(1 for r in assessed if r.status in (DiscrepancyType.MATCH, DiscrepancyType.MATCH_ABSENT))
        agreement_rate = matches / len(assessed) if assessed else 0.0
        
        # Risk level
        if not assessed:
            risk_level = 'unknown'
            crs_result['decision'] = 'Insufficient image evidence'
        elif agreement_rate >= self.verification_config.agreement_threshold_high:
            risk_level = 'low'
        elif agreement_rate >= self.verification_config.agreement_threshold_medium:
            risk_level = 'medium'
        else:
            risk_level = 'high'
        
        return {
            'measurement_comparisons': [
                {
                    'finding': r.finding_name,
                    'status': r.status.value,
                    'ai_value': r.ai_value,
                    'report_value': r.report_value,
                    'ai_confidence': r.ai_confidence,
                    'report_uncertainty': r.report_uncertainty,
                    'severity': r.severity,
                    'details': r.details
                }
                for r in measurement_results
            ],
            'structure_comparisons': [
                {
                    'finding': r.finding_name,
                    'status': r.status.value,
                    'ai_present': r.ai_value,
                    'report_mentioned': r.report_value,
                    'ai_confidence': r.ai_confidence,
                    'report_uncertainty': r.report_uncertainty,
                    'severity': r.severity,
                    'details': r.details
                }
                for r in structure_results
            ],
            'semantic_similarity': round(semantic_sim, 3),
            'confidence_score': round(confidence_score, 3),
            'discrepancy_score': round(discrepancy_score, 3),
            'crs': crs_result,
            'agreement_rate': round(agreement_rate, 3),
            'risk_level': risk_level,
            'discrepancy_counts': discrepancy_counts,
            'parsed_report': parsed_report
        }


def get_verification_engine() -> VerificationEngine:
    """Get singleton verification engine instance."""
    if not hasattr(get_verification_engine, "_instance"):
        get_verification_engine._instance = VerificationEngine()
    return get_verification_engine._instance