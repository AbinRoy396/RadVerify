"""Clinical report NLP parser with spaCy-based negation/uncertainty handling."""

from __future__ import annotations

import re
from typing import Dict, Any, List, Optional, Tuple
import warnings

warnings.filterwarnings('ignore')

try:
    import spacy
    SPACY_AVAILABLE = True
except ImportError:
    SPACY_AVAILABLE = False
    spacy = None

from .config import get_config, NLPConfig


class ClinicalReportParser:
    """Parses fetal ultrasound reports to extract structured findings."""
    
    def __init__(self, config: Optional[NLPConfig] = None):
        self.config = config or get_config().nlp
        self.nlp = None
        self._init_spacy()
    
    def _init_spacy(self):
        """Initialize spaCy model."""
        if SPACY_AVAILABLE:
            try:
                self.nlp = spacy.load(self.config.spacy_model)
            except Exception as e:
                print(f"Warning: Could not load spaCy model '{self.config.spacy_model}': {e}")
                self.nlp = None
    
    def extract_sentences(self, text: str) -> List[str]:
        """Extract sentences from text."""
        if self.nlp:
            doc = self.nlp(text)
            return [sent.text.strip() for sent in doc.sents]
        else:
            sentences = re.split(r'[.!?]+', text)
            return [s.strip() for s in sentences if s.strip()]
    
    def detect_negation(self, sentence: str) -> bool:
        """Detect if sentence contains negation."""
        sentence_lower = sentence.lower()
        return any(keyword in sentence_lower for keyword in self.config.negation_keywords)
    
    def detect_uncertainty(self, sentence: str) -> str:
        """
        Detect uncertainty level in sentence.
        
        Returns:
            'definite', 'possible', or 'unlikely'
        """
        sentence_lower = sentence.lower()
        
        if any(keyword in sentence_lower for keyword in self.config.uncertainty_keywords):
            return 'possible'
        elif self.detect_negation(sentence):
            return 'unlikely'
        else:
            return 'definite'
    
    def extract_measurements(self, text: str) -> Dict[str, Any]:
        """Extract biometric measurements from text."""
        measurements = {}
        text_lower = text.lower()
        
        for param, keywords in self.config.biometry_keywords.items():
            found = False
            for keyword in keywords:
                pattern = rf'{re.escape(keyword)}[:\s]+(\d+\.?\d*)\s*mm'
                match = re.search(pattern, text_lower)
                
                if match:
                    value = float(match.group(1))
                    measurements[param] = {
                        'value': value,
                        'unit': 'mm',
                        'mentioned': True,
                        'keyword_matched': keyword
                    }
                    found = True
                    break
            
            if not found:
                measurements[param] = {
                    'value': None,
                    'unit': 'mm',
                    'mentioned': False,
                    'keyword_matched': None
                }
        
        return measurements
    
    def extract_structure_mentions(self, text: str) -> Dict[str, Any]:
        """Extract mentions of anatomical structures with negation/uncertainty."""
        structure_mentions = {}
        sentences = self.extract_sentences(text)
        text_lower = text.lower()
        
        for category, keywords in self.config.structure_keywords.items():
            category_findings = {}
            
            for keyword in keywords:
                if keyword in text_lower:
                    relevant_sentences = [
                        sent for sent in sentences 
                        if keyword in sent.lower()
                    ]
                    
                    if relevant_sentences:
                        negated = any(
                            self.detect_negation(sent) 
                            for sent in relevant_sentences
                        )
                        
                        uncertainty = 'definite'
                        for sent in relevant_sentences:
                            sent_uncertainty = self.detect_uncertainty(sent)
                            if sent_uncertainty != 'definite':
                                uncertainty = sent_uncertainty
                                break
                        
                        category_findings[keyword] = {
                            'mentioned': True,
                            'negated': negated,
                            'uncertainty_level': uncertainty,
                            'relevant_sentences': relevant_sentences
                        }
            
            if category_findings:
                structure_mentions[category] = category_findings
        
        return structure_mentions
    
    def parse(self, report_text: str) -> Dict[str, Any]:
        """
        Complete parsing pipeline for clinical report.
        
        Returns:
            Structured findings with measurements, structures, and metadata
        """
        measurements = self.extract_measurements(report_text)
        structures = self.extract_structure_mentions(report_text)
        sentences = self.extract_sentences(report_text)
        
        return {
            'measurements': measurements,
            'structures': structures,
            'total_sentences': len(sentences),
            'raw_text': report_text,
            'parser_version': 'spacy' if self.nlp else 'regex_fallback'
        }
    
    def get_finding_vector(self, parsed_report: Dict[str, Any], 
                           class_names: List[str]) -> np.ndarray:
        """
        Convert parsed report to a binary finding vector aligned with classifier classes.
        
        This enables semantic similarity computation between image and report.
        """
        import numpy as np
        
        vector = np.zeros(len(class_names), dtype=np.float32)
        structures = parsed_report.get('structures', {})
        measurements = parsed_report.get('measurements', {})
        
        # Map classifier classes to report structures/measurements
        class_to_report_map = {
            'abdomen': ('abdomen', 'AC'),
            'femur': ('femur', 'FL'),
            'cerebellum': ('cerebellum', None),
            'skull': ('skull', 'BPD'),  # Skull relates to BPD/HC
            'ventricles': ('ventricles', None),
            'four_chamber': ('four_chamber', None)
        }
        
        for i, class_name in enumerate(class_names):
            struct_cat, meas_param = class_to_report_map.get(class_name, (None, None))
            score = 0.0
            
            # Check structure mention
            if struct_cat and struct_cat in structures:
                for keyword, finding in structures[struct_cat].items():
                    if finding.get('mentioned') and not finding.get('negated'):
                        # Weight by uncertainty
                        unc = finding.get('uncertainty_level', 'definite')
                        if unc == 'definite':
                            score = max(score, 1.0)
                        elif unc == 'possible':
                            score = max(score, 0.6)
                        elif unc == 'unlikely':
                            score = max(score, 0.2)
            
            # Check measurement mention
            if meas_param and meas_param in measurements:
                if measurements[meas_param].get('mentioned'):
                    score = max(score, 1.0)
            
            vector[i] = score
        
        return vector


def get_report_parser() -> ClinicalReportParser:
    """Get singleton report parser instance."""
    if not hasattr(get_report_parser, "_instance"):
        get_report_parser._instance = ClinicalReportParser()
    return get_report_parser._instance