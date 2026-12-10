"""Orchestrates the end-to-end verification workflow."""

from __future__ import annotations

import io
import cv2
import numpy as np
from typing import List, Tuple, Dict, Any

from .models import VerificationBundle
from .telemetry import get_telemetry_client
from .tracing import TraceRecorder
from .integrated_pipeline import get_pipeline, IntegratedPipeline


def _load_image_from_upload(uploaded_file) -> np.ndarray:
    """Load image from uploaded file object."""
    raw_bytes = uploaded_file.getvalue()
    np_buffer = np.frombuffer(raw_bytes, dtype=np.uint8)
    image = cv2.imdecode(np_buffer, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Failed to decode image. Ensure the file is a valid JPG or PNG scan.")
    return image


def run_verification(uploaded_image, report_text: str) -> Tuple[VerificationBundle, List[str]]:
    """Runs the complete integrated pipeline and returns a structured bundle plus notes."""

    tracer = TraceRecorder()
    telemetry = get_telemetry_client()

    context = {"filename": getattr(uploaded_image, "name", "unknown")}
    telemetry.record_event("verification_start", context)

    try:
        # Load image
        image = _load_image_from_upload(uploaded_image)
        tracer.add("Input", f"Image loaded: {image.shape}")

        # Run integrated pipeline
        pipeline = get_pipeline()
        result = pipeline.run(image, report_text)
        
        tracer.add("Pipeline", f"Completed in {result['timing']['total_ms']:.1f}ms")
        tracer.add("Classification", f"Top: {result['classification']['top_class']} ({result['classification']['top_confidence']:.2%})")
        tracer.add("Biometry", f"BPD={result['biometry'].get('BPD',{}).get('value')}, HC={result['biometry'].get('HC',{}).get('value')}, AC={result['biometry'].get('AC',{}).get('value')}, FL={result['biometry'].get('FL',{}).get('value')}")
        tracer.add("Verification", f"CRS={result['verification']['crs']['crs']}, Decision={result['verification']['crs']['decision']}, Agreement={result['verification']['agreement_rate']:.2%}")

        # Convert to VerificationBundle for frontend compatibility
        bundle = pipeline.to_verification_bundle(result)
        processing_notes = tracer.as_strings()

    except Exception as exc:
        telemetry.record_event(
            "verification_error",
            {**context, "error": str(exc.__class__.__name__), "detail": str(exc)},
        )
        raise
    else:
        telemetry.record_event(
            "verification_success",
            {**context, "status": bundle.comparison.status, "crs": result['verification']['crs']['crs']},
        )
        return bundle, processing_notes


def run_verification_raw(image: np.ndarray, report_text: str) -> Dict[str, Any]:
    """Run verification with raw numpy image (for testing/batch processing)."""
    pipeline = get_pipeline()
    return pipeline.run(image, report_text)
