"""
Report Synthesizer Module
Generates natural language medical narratives from structured AI findings.
Supports LLM integration (Gemini) with smart template fallbacks.
"""

import os
from typing import Dict, Any
import yaml

class ReportSynthesizer:
    """Synthesizes human-readable medical reports from AI data."""
    
    def __init__(self, config_path: str = "config/config.yaml"):
        """Initialize synthesizer with optional API keys."""
        self.config = self._load_config(config_path)
        self.api_key = os.environ.get("GEMINI_API_KEY") if os.environ.get("RADVERIFY_ENABLE_GEMINI") == "1" else None
        
    def _load_config(self, config_path: str) -> Dict[str, Any]:
        try:
            with open(config_path, 'r') as f:
                return yaml.safe_load(f)
        except Exception:
            return {}

    def synthesize(self, ai_findings: Dict[str, Any], *, consent=False) -> str:
        """
        Generate a textual narrative report.
        
        Args:
            ai_findings: Dictionary of AI results
            
        Returns:
            String containing the medical narrative
        """
        if self.api_key and consent:
            summary = {"biometry": {key: {"value": value.get("value"), "unit": value.get("unit")}
                                      for key,value in ai_findings.get("biometry",{}).items()}}
            return self._synthesize_llm(summary)
        else:
            return self._synthesize_template(ai_findings)

    def _synthesize_llm(self, ai_findings: Dict[str, Any]) -> str:
        """Use Gemini to generate a professional report."""
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            model = genai.GenerativeModel('gemini-pro')
            
            prompt = f"""
            Summarize these research outputs. Preserve uncertainty. Do not infer diagnoses, normal anatomy, viability, or measurements.
            {ai_findings}
            
            Focus on:
            1. Presentation and Biometry
            2. Anatomical structures
            3. Impression
            
            Keep it clinical and structured.
            """
            
            response = model.generate_content(prompt)
            return response.text
        except Exception:
            return self._synthesize_template(ai_findings)

    def _synthesize_template(self, ai_findings: Dict[str, Any]) -> str:
        """Generate report using intelligent templates."""
        report = ["# Fetal ultrasound research summary", "Research use only. Clinical validation is required."]
        for name, result in ai_findings.get("biometry", {}).items():
            value = result.get("value")
            text = "Unverifiable" if value is None else f"{value} {result['unit']}"
            report.append(f"- {name}: {text}")
        evidence = [
            name.replace("_", " ")
            for structures in ai_findings.get("structures_detected", {}).values()
            for name, data in structures.items() if data.get("present")
        ]
        if evidence:
            report.append("Model plane evidence: " + ", ".join(evidence))
        return "\n".join(report)
