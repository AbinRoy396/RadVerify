"""FastAPI wrapper exposing the RadVerify verification pipeline."""
from __future__ import annotations

import asyncio
import base64
from datetime import datetime, timezone
import hmac
from threading import Lock
import io
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from collections import defaultdict, deque
from importlib import metadata
from pathlib import Path
import re
from typing import Any, Deque, Dict, List

import numpy as np
from fastapi import Body, Depends, FastAPI, File, Form, HTTPException, Request, Security, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from fastapi.security.api_key import APIKey, APIKeyHeader
from PIL import Image

from modules.database import CaseDatabase
from modules.report_exports import pdf, payload
from modules.model_registry import ROOT as MODEL_ROOT, records, verified_path

RETAIN_CASES = os.getenv("RADVERIFY_RETAIN_CASES", "0") == "1"
JOB_TTL_SECONDS = int(os.getenv("RADVERIFY_JOB_TTL_SECONDS", "900"))
MAX_JOBS = int(os.getenv("RADVERIFY_MAX_JOBS", "32"))
INFERENCE_LOCK = Lock()

MAX_UPLOAD_BYTES = int(os.getenv("RADVERIFY_MAX_UPLOAD_BYTES", str(20 * 1024 * 1024)))
REQUEST_TIMEOUT_SECONDS = float(os.getenv("RADVERIFY_REQUEST_TIMEOUT_SECONDS", "120"))
RATE_LIMIT_REQUESTS = int(os.getenv("RADVERIFY_RATE_LIMIT_REQUESTS", "30"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RADVERIFY_RATE_LIMIT_WINDOW_SECONDS", "60"))
MAX_IMAGE_DIMENSION = int(os.getenv("RADVERIFY_MAX_IMAGE_DIMENSION", "8192"))
REDIS_URL = os.getenv("RADVERIFY_REDIS_URL", "")
ALLOWED_CONTENT_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/bmp",
    "image/tiff",
    "application/dicom",
    "application/dicom+json",
    "application/octet-stream",
}
API_KEY_ENV = "RADVERIFY_API_KEY"
API_KEY = os.getenv(API_KEY_ENV)
INFERENCE_DEVICE = os.getenv("RADVERIFY_DEVICE", "auto").lower()
if INFERENCE_DEVICE not in {"auto", "cpu", "cuda"}:
    raise ValueError("RADVERIFY_DEVICE must be auto, cpu, or cuda")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
SETTINGS_FILE = Path("data") / "settings.json"
SETTINGS_CACHE: Dict[str, Any] = {}


def _load_settings() -> Dict[str, Any]:
    if SETTINGS_FILE.exists():
        try:
            return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_settings(data: Dict[str, Any]) -> None:
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


class InMemoryRateLimiter:
    """Simple per-client fixed-window limiter."""

    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._events: Dict[str, Deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.time()
        bucket = self._events[key]
        while bucket and (now - bucket[0]) > self.window_seconds:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True


class RedisRateLimiter:
    """Redis-backed fixed-window limiter for multi-instance deployments."""

    def __init__(self, redis_url: str, max_requests: int, window_seconds: int):
        if not redis:
            raise RuntimeError("redis package is not installed")
        self.client = redis.Redis.from_url(redis_url, decode_responses=True)
        self.max_requests = max_requests
        self.window_seconds = window_seconds

    def allow(self, key: str) -> bool:
        redis_key = f"radverify:ratelimit:{key}"
        try:
            current = self.client.incr(redis_key)
            if current == 1:
                self.client.expire(redis_key, self.window_seconds)
            return current <= self.max_requests
        except Exception:
            # Fail open to preserve availability; middleware logs still capture issues.
            return True


class AppMetrics:
    """Tracks lightweight API metrics in memory."""

    def __init__(self):
        self.requests_total = 0
        self.requests_failed = 0
        self.enhancements_by_method: Dict[str, int] = defaultdict(int)
        self.latencies_ms: Deque[float] = deque(maxlen=500)

    def record(self, success: bool, latency_ms: float, enhancement_method: str | None = None):
        self.requests_total += 1
        if not success:
            self.requests_failed += 1
        if enhancement_method:
            self.enhancements_by_method[enhancement_method] += 1
        self.latencies_ms.append(latency_ms)

    def snapshot(self) -> Dict[str, Any]:
        count = len(self.latencies_ms)
        avg_latency = (sum(self.latencies_ms) / count) if count else 0.0
        return {
            "requests_total": self.requests_total,
            "requests_failed": self.requests_failed,
            "error_rate": round(self.requests_failed / self.requests_total, 4) if self.requests_total else 0.0,
            "latency_avg_ms": round(avg_latency, 2),
            "latency_samples": count,
            "enhancements_by_method": dict(self.enhancements_by_method),
        }


class JobStore:
    """In-memory async job tracker for long-running verification requests."""

    def __init__(self):
        self.jobs: Dict[str, Dict[str, Any]] = {}
        self.lock = asyncio.Lock()

    def _prune(self):
        now = time.time()
        expired = [key for key, value in self.jobs.items()
                   if value["status"] in {"completed", "failed"} and now - value["updated_at"] > JOB_TTL_SECONDS]
        for key in expired:
            self.jobs.pop(key)

    async def delete(self, job_id: str):
        async with self.lock:
            return self.jobs.pop(job_id, None)

    async def create(self, request_id: str) -> str:
        job_id = str(uuid.uuid4())
        async with self.lock:
            self._prune()
            if len(self.jobs) >= MAX_JOBS:
                _error(429, "job_capacity", "Local analysis capacity reached", request_id=request_id)
            self.jobs[job_id] = {
                "job_id": job_id,
                "request_id": request_id,
                "status": "queued",
                "created_at": time.time(),
                "updated_at": time.time(),
                "result": None,
                "error": None,
            }
        return job_id

    async def set_running(self, job_id: str):
        async with self.lock:
            if job_id in self.jobs:
                self.jobs[job_id]["status"] = "running"
                self.jobs[job_id]["updated_at"] = time.time()

    async def set_result(self, job_id: str, result: Dict[str, Any]):
        async with self.lock:
            if job_id in self.jobs:
                self.jobs[job_id]["status"] = "completed"
                self.jobs[job_id]["updated_at"] = time.time()
                self.jobs[job_id]["result"] = result

    async def set_error(self, job_id: str, error: str):
        async with self.lock:
            if job_id in self.jobs:
                self.jobs[job_id]["status"] = "failed"
                self.jobs[job_id]["updated_at"] = time.time()
                self.jobs[job_id]["error"] = error

def _error(status_code: int, code: str, message: str, *, stage: str | None = None, request_id: str | None = None):
    detail: Dict[str, Any] = {"code": code, "message": message}
    if stage:
        detail["stage"] = stage
    if request_id:
        detail["request_id"] = request_id
    raise HTTPException(status_code=status_code, detail=detail)


def _get_version(pkg_name: str) -> str:
    try:
        return metadata.version(pkg_name)
    except Exception:
        return "unknown"


def _check_optional_dependencies() -> Dict[str, Any]:
    status: Dict[str, Any] = {
        "tensorflow": False,
        "spacy": False,
        "spacy_model": False,
        "realesrgan": False,
    }
    try:
        import tensorflow  # noqa: F401
        status["tensorflow"] = True
    except Exception:
        pass
    try:
        import spacy  # noqa: F401
        status["spacy"] = True
        try:
            import spacy as _spacy
            _spacy.load("en_core_web_sm")
            status["spacy_model"] = True
        except Exception:
            pass
    except Exception:
        pass
    try:
        import basicsr  # noqa: F401
        import realesrgan  # noqa: F401
        status["realesrgan"] = True
    except Exception:
        pass
    # Gemini is opt-in; disabled by default
    try:
        import google.generativeai  # noqa: F401
        status["gemini"] = True
    except Exception:
        status["gemini"] = False
    return status


def _save_enhanced_image(image: np.ndarray, output_dir: str = "logs") -> str:
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    out_path = Path(output_dir) / f"enhanced_{uuid.uuid4().hex}.png"
    img = image
    if img.dtype != np.uint8:
        img = np.clip(img, 0, 255)
        if img.max() <= 1.0:
            img = (img * 255).astype(np.uint8)
        else:
            img = img.astype(np.uint8)
    Image.fromarray(img).save(out_path)
    return str(out_path)


def _looks_like_dicom(data: bytes) -> bool:
    return len(data) >= 132 and data[128:132] == b"DICM"


def _detect_mime_mime(data: bytes) -> str:
    header = data[:16]
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if header[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if header[:2] == b"BM":
        return "image/bmp"
    if header[:4] in (b"II\x00", b"MM\x00*"):
        return "image/tiff"
    if _looks_like_dicom(data):
        return "application/dicom"
    return "unknown"


def _validate_image_dimensions(data: bytes, request_id: str):
    if _looks_like_dicom(data):
        try:
            import pydicom
            header = pydicom.dcmread(io.BytesIO(data), stop_before_pixels=True)
            width, height = int(header.Columns), int(header.Rows)
            if int(header.get("NumberOfFrames", 1)) != 1:
                _error(415, "multiple_dicom_frames", "Upload a single DICOM frame", request_id=request_id)
        except HTTPException:
            raise
        except Exception:
            _error(400, "invalid_dicom_header", "Invalid DICOM metadata", request_id=request_id)
        if not 0 < width <= MAX_IMAGE_DIMENSION or not 0 < height <= MAX_IMAGE_DIMENSION:
            _error(413, "image_dimensions_too_large", "DICOM dimensions exceed upload policy", request_id=request_id)
        return
    try:
        with Image.open(io.BytesIO(data)) as img:
            width, height = img.size
    except Exception:
        _error(400, "invalid_image_bytes", "Invalid image content", request_id=request_id)
    if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
        _error(
            413,
            "image_dimensions_too_large",
            f"Image dimensions exceed max {MAX_IMAGE_DIMENSION}px",
            request_id=request_id,
        )


def _check_upload(scan: UploadFile, data: bytes, request_id: str):
    if not data:
        _error(400, "empty_upload", "Uploaded scan is empty.", request_id=request_id)
    if len(data) > MAX_UPLOAD_BYTES:
        _error(
            413,
            "payload_too_large",
            f"Upload too large. Max bytes: {MAX_UPLOAD_BYTES}",
            request_id=request_id,
        )
    content_type = (scan.content_type or "").lower()
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        _error(
            415,
            "unsupported_media_type",
            f"Unsupported content type: {content_type}",
            request_id=request_id,
        )
    magic_type = _detect_mime_mime(data)
    if magic_type == "unknown":
        _error(415, "unsupported_file_signature", "Unknown or unsupported file signature", request_id=request_id)
    _validate_image_dimensions(data, request_id)


def _check_model_compatibility() -> Dict[str, Any]:
    info = {"ok": True, "reason": "ok"}
    try:
        analyzer = pipeline.ai_analyzer
        labels = analyzer.labels or []
        model = analyzer.model
        if getattr(analyzer, "model_type", "") != "custom_trained":
            info["ok"] = True
            info["reason"] = "custom_model_not_loaded"
            return info
        if hasattr(model, "output_shape"):
            output_units = int(model.output_shape[-1])
            info["output_units"] = output_units
            info["labels_count"] = len(labels)
            if labels and output_units != len(labels):
                info["ok"] = False
                info["reason"] = "label_model_mismatch"
        return info
    except Exception as exc:
        return {"ok": False, "reason": f"compatibility_check_failed: {exc}"}


def _sanitize_results_for_response(results: Dict[str, Any], request_id: str, start: float) -> Dict[str, Any]:
    def encode(image):
        stream = io.BytesIO()
        Image.fromarray(image).save(stream, format="PNG")
        return base64.b64encode(stream.getvalue()).decode("ascii")

    enhanced = results.pop("enhanced_image", None)
    results.pop("original_image", None)
    results["enhanced_image_path"] = None
    if enhanced is not None:
        results["enhanced_png_base64"] = encode(enhanced)
    for stage in results.get("research", {}).values():
        for key in ("grad_cam", "mask", "overlay"):
            if key in stage:
                stage[key + "_png_base64"] = encode(stage.pop(key))
    if RETAIN_CASES:
        path = _save_enhanced_image(enhanced) if enhanced is not None else None
        results["enhanced_image_path"] = path
        results["case_id"] = db.save_case({
            "patient_id": request_id, "ai_findings": results.get("ai_findings", {}),
            "doctor_findings": results.get("doctor_findings", {}),
            "verification_results": results.get("verification_results", {}),
            "comparison_report": results.get("comparison_report_text", ""),
            "medical_narrative": results.get("medical_narrative", ""),
            "image_path": path,
        })
    else:
        results["case_id"] = None
    results["request_id"] = request_id
    results["created_at"] = datetime.now(timezone.utc).isoformat()
    results["runtime_ms"] = round((time.perf_counter() - start) * 1000, 2)
    return results


def _run_pipeline(data, filename, report, enhance, research_mode, plane_reviewed, consent_explanation):
    image = io.BytesIO(data)
    image.name = "scan" + Path(filename.replace(chr(92), "/")).suffix.lower()
    # Hold the thread lock until native inference actually stops, including after an HTTP timeout.
    with INFERENCE_LOCK:
        return pipeline.process(image, report, enhance, research_mode=research_mode,
                                plane_reviewed=plane_reviewed, consent_explanation=consent_explanation,
                                research_device=INFERENCE_DEVICE)


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/health/details")
def health_details() -> Dict[str, Any]:
    return {
        "status": "ok",
        "optional": STARTUP_STATUS.get("optional", _check_optional_dependencies()),
        "enhancer_check": STARTUP_STATUS.get("enhancer_check", {}),
        "model_compatibility": STARTUP_STATUS.get("model_compatibility", {}),
        "versions": STARTUP_STATUS.get("versions", {}),
        "security": {"api_key_configured": bool(API_KEY)},
        "ratelimiter": "redis" if isinstance(RATE_LIMITER, RedisRateLimiter) else "memory",
    }


@app.get("/ready")
def ready() -> Dict[str, Any]:
    model_ok = STARTUP_STATUS.get("model_compatibility", {}).get("ok", True)
    enhancer_ok = STARTUP_STATUS.get("enhancer_check", {}).get("ok", True)
    api_key_ok = bool(API_KEY)
    is_ready = bool(model_ok and enhancer_ok and api_key_ok)
    return {
        "status": "ready" if is_ready else "degraded",
        "ready": is_ready,
        "checks": {
            "model_compatibility": model_ok,
            "enhancer": enhancer_ok,
            "api_key_configured": api_key_ok,
        },
    }


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    start = time.perf_counter()
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    request.state.request_id = request_id
    response = None
    success = False
    try:
        response = await call_next(request)
        success = response.status_code < 400
        return response
    finally:
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        enhancement_method = getattr(request.state, "enhancement_method", None)
        METRICS.record(success=success, latency_ms=elapsed_ms, enhancement_method=enhancement_method)
        if PROM_REQUESTS_TOTAL:
            PROM_REQUESTS_TOTAL.inc()
        if not success and PROM_REQUESTS_FAILED:
            PROM_REQUESTS_FAILED.inc()
        if PROM_LATENCY_MS:
            PROM_LATENCY_MS.observe(elapsed_ms)
        snapshot = METRICS.snapshot()
        if PROM_ERROR_RATE:
            PROM_ERROR_RATE.set(snapshot["error_rate"])
        if enhancement_method and PROM_ENHANCEMENT_METHOD:
            PROM_ENHANCEMENT_METHOD.labels(method=enhancement_method).inc()
        log_payload = {
            "event": "http_request",
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status": getattr(response, "status_code", 500),
            "latency_ms": round(elapsed_ms, 2),
            "client": request.client.host if request.client else "unknown",
        }
        logger.info(json.dumps(log_payload))\n        \"application\": \"research_only\",\n        \"active_model\": \"phase3\",\n        \"architecture\": spec[\"architecture\"],\n        \"checkpoint\": spec[\"checkpoint\"],\n        \"sha256\": spec[\"sha256\"],\n        \"checkpoint_ready\": checkpoint_ready,\n        \"checkpoint_error\": checkpoint_error,\n        \"input_resolution\": spec[\"input_resolution\"],\n        \"classes\": spec[\"classes\"],\n        \"preprocessing\": spec[\"preprocessing\"],\n        \"ood_gate\": \"unavailable\",\n        \"ood_reason\": \"no_compatible_validated_gate_for_selected_classifier\",\n        \"requested_device\": INFERENCE_DEVICE,\n        \"inference_device\": selected_device,\n        \"cuda_available\": cuda_available,\n        \"gpu_name\": gpu_name,\n        \"temperature\": spec.get(\"temperature\", \"N/A\"),\n        \"accuracy\": {\n            \"historical\": ACCURACY_HISTORICAL,\n            \"external_three_class\": ACCURACY_EXTERNAL,\n            \"balanced\": ACCURACY_BALANCED,\n            \"macro_f1\": MACRO_F1,\n        },\n    }