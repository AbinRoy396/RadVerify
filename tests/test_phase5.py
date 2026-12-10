"""Phase 5 contract tests. All report text is a software fixture."""
import importlib
import io
import time
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from modules.model_registry import verified_path
from modules.report_exports import pdf, payload
from modules.research_inference import classify, head_circumference


def test_checkpoint_tamper_and_escape(tmp_path):
    import hashlib
    checkpoint=tmp_path/"weights"
    checkpoint.write_bytes(b"fixture")
    spec={"checkpoint":"weights","sha256":hashlib.sha256(b"fixture").hexdigest()}
    assert verified_path(spec,tmp_path)==checkpoint
    checkpoint.write_bytes(b"modified")
    with pytest.raises(ValueError,match="checksum"):
        verified_path(spec,tmp_path)
    with pytest.raises(ValueError,match="outside"):
        verified_path({**spec,"checkpoint":"../weights"},tmp_path)


@pytest.mark.parametrize("spacing,review,reason",[(None,True,"missing_calibration"),((.2,.2),False,"researcher_plane_review_required")])
def test_hc_abstains_before_loading(spacing,review,reason):
    assert head_circumference(None,spacing,plane_reviewed=review)["reason"]==reason


def test_exports_omit_raw_report_and_images_by_default():
    result={"doctor_findings":{"raw_text":"REDACT_ME"},"research":{"hc":{"overlay_png_base64":"private"}}}
    assert "REDACT_ME" not in str(payload(result))
    assert "private" not in str(payload(result))
    assert pdf(result).startswith(b"%PDF-")


def test_async_export_and_delete(monkeypatch):
    monkeypatch.setenv("RADVERIFY_API_KEY","phase5-test")
    monkeypatch.setenv("RADVERIFY_RETAIN_CASES","0")
    import api_server
    module=importlib.reload(api_server)
    image=io.BytesIO()
    Image.new("RGB",(128,128),"gray").save(image,format="PNG")
    headers={"X-API-Key":"phase5-test"}
    with TestClient(module.app) as client:
        created=client.post("/verify-async",headers=headers,files={"scan":("../sample.png",image.getvalue(),"image/png")},
                            data={"report":"Software fixture for fetal imaging. Head circumference is listed at 175 mm.","enhance":"false"})
        assert created.status_code==200,created.text
        path="/verify-async/"+created.json()["job_id"]
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            job=client.get(path,headers=headers).json()
            if job["status"] in {"completed","failed"}:
                break
            time.sleep(.05)
        assert job["status"]=="completed",job
        assert job["result"]["case_id"] is None
        assert job["result"]["verification_results"]["measurement_comparisons"]["HC"]["finding_status"]=="unverifiable"
        assert client.get(path+"/export/pdf",headers=headers).content.startswith(b"%PDF-")
        assert client.get(path+"/export/json",headers=headers).json()["findings"]
        assert client.delete(path,headers=headers).status_code==200
        assert client.get(path,headers=headers).status_code==404


def test_retained_case_delete_limits_files(monkeypatch, tmp_path):
    from modules.database import CaseDatabase
    import api_server

    monkeypatch.chdir(tmp_path)
    database = CaseDatabase(str(tmp_path / "db" / "test.db"))
    monkeypatch.setattr(api_server, "db", database)
    monkeypatch.setattr(api_server, "API_KEY", "delete-test")
    logs = tmp_path / "logs"
    logs.mkdir()
    stored = logs / ("enhanced_" + "a"*32 + ".png")
    stored.write_bytes(b"managed fixture")
    protected = tmp_path / "private.png"
    protected.write_bytes(b"unmanaged fixture")
    managed_id = database.save_case({"image_path": str(stored)})
    protected_id = database.save_case({"image_path": str(protected)})
    client = TestClient(api_server.app)
    headers = {"X-API-Key": "delete-test"}
    assert client.delete(f"/case/{managed_id}").status_code == 403
    assert client.delete(f"/case/{protected_id}", headers=headers).status_code == 409
    assert protected.exists() and database.get_case(protected_id)
    assert client.delete(f"/case/{managed_id}", headers=headers).status_code == 200
    assert not stored.exists() and database.get_case(managed_id) is None


def test_invalid_image_validation_precedes_checkpoint_loading(monkeypatch):
    import numpy as np

    class Guard:
        def __call__(self, *args, **kwargs):
            raise AssertionError("checkpoint loader must not run")

    monkeypatch.setattr("modules.research_inference.MODELS.get", Guard())
    uniform = np.full((128, 128, 3), 127, dtype=np.float32)
    assert classify(uniform)["reason"] == "uniform_or_invalid_image"
    horizontal_pattern = np.tile(np.arange(128, dtype=np.float32), (128, 1))
    with pytest.raises(AssertionError, match="checkpoint loader must not run"):
        classify(horizontal_pattern)


def test_valid_image_missing_checkpoint(monkeypatch):
    import numpy as np

    try:
        import torch  # noqa: F401
    except ModuleNotFoundError:
        pytest.skip("PyTorch unavailable in this test interpreter")

    def missing(*args, **kwargs):
        raise FileNotFoundError("missing checkpoint")

    monkeypatch.setattr("modules.research_inference.MODELS.get", missing)
    patterned = np.indices((128, 128), dtype=np.float32).sum(axis=0)[..., None]
    patterned = np.repeat(patterned, 3, axis=2)
    from modules.research_inference import classify
    with pytest.raises(FileNotFoundError, match="missing checkpoint"):
        classify(patterned)


def test_runtime_reports_verified_classifier_and_unavailable_ood(monkeypatch):
    import api_server

    monkeypatch.setattr(api_server, "API_KEY", "runtime-test")
    monkeypatch.setattr(api_server, "INFERENCE_DEVICE", "cpu")
    monkeypatch.setattr(api_server, "verified_path", lambda spec, root: root / spec["checkpoint"])
    with TestClient(api_server.app) as client:
        assert client.get("/runtime").status_code == 403
        response = client.get("/runtime", headers={"X-API-Key": "runtime-test"})
    assert response.status_code == 200
    status = response.json()
    assert status["active_model"] == "phase3"
    assert status["checkpoint_ready"] is True
    assert status["sha256"] == "d5759da6d77e664ac2722d741d0947783b6dcea385bb9137e5031e4f83186d0b"
    assert status["input_resolution"] == 256
    assert status["inference_device"] == "cpu"
    assert status["ood_gate"] == "unavailable"


def test_explanation_requires_both_controls_and_whitelists_payload(monkeypatch):
    from modules.report_synthesizer import ReportSynthesizer

    calls = []
    monkeypatch.setenv("GEMINI_API_KEY", "local-test-key")
    monkeypatch.delenv("RADVERIFY_ENABLE_GEMINI", raising=False)
    monkeypatch.setattr(ReportSynthesizer, "_synthesize_llm", lambda _, summary: calls.append(summary))
    findings = {"raw_text": "private text", "biometry": {"HC": {"value": 175, "unit": "mm", "extra": "private"}}}
    ReportSynthesizer().synthesize(findings, consent=True)
    monkeypatch.setenv("RADVERIFY_ENABLE_GEMINI", "1")
    service = ReportSynthesizer()
    service.synthesize(findings)
    assert not calls
    service.synthesize(findings, consent=True)
    assert calls == [{"biometry": {"HC": {"value": 175, "unit": "mm"}}}]


def test_concurrent_non_ultrasound_report_perturbation(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import api_server

    monkeypatch.setattr(api_server, "API_KEY", "concurrency-test")
    monkeypatch.setattr(api_server, "RETAIN_CASES", False)
    image = io.BytesIO()
    Image.new("L", (128, 128), 127).save(image, format="PNG")
    headers = {"X-API-Key": "concurrency-test"}
    with TestClient(api_server.app) as client:
        def submit(value):
            response = client.post("/verify-async", headers=headers,
                                   files={"scan": ("non-ultrasound.png", image.getvalue(), "image/png")},
                                   data={"report": f"Synthetic software fixture. The recorded head circumference is {value} mm.",
                                         "research_mode": "true", "enhance": "false"})
            assert response.status_code == 200, response.text
            return "/verify-async/" + response.json()["job_id"]

        with ThreadPoolExecutor(max_workers=2) as executor:
            paths = list(executor.map(submit, [175, 210]))
        assert len(set(paths)) == 2
        for path in paths:
            deadline = time.monotonic() + 35
            while time.monotonic() < deadline:
                job = client.get(path, headers=headers).json()
                if job["status"] in {"completed", "failed"}:
                    break
                time.sleep(.05)
            assert job["status"] == "completed", job.get("error")
            assert job["result"]["research"]["classification"]["reason"] == "uniform_or_invalid_image"
            assert job["result"]["verification_results"]["measurement_comparisons"]["HC"]["finding_status"] == "unverifiable"
            assert client.delete(path, headers=headers).status_code == 200


def test_primary_frontend_serves_same_origin_without_secret(monkeypatch):
    import api_server

    monkeypatch.setattr(api_server, "API_KEY", "private-runtime-fixture")
    client = TestClient(api_server.app)
    for path in ("/", "/styles.css", "/script.js"):
        response = client.get(path)
        assert response.status_code == 200
        assert "private-runtime-fixture" not in response.text
    assert 'src="./script.js"' in client.get("/").text
    script = client.get("/script.js").text
    assert 'request("/verify-async"' in script
    assert "mockRunAnalysis" not in script
    assert client.get("/runtime").status_code == 403


def test_restore_is_verified_and_non_overwriting(tmp_path):
    import hashlib
    from scripts.restore_model import restore

    source = tmp_path / "source.pt"
    source.write_bytes(b"known checkpoint content")
    spec = {"checkpoint": "nested/weights.pt", "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
    target = restore(tmp_path, spec, source)
    assert target.read_bytes() == source.read_bytes()
    target.write_bytes(b"existing different input")
    with pytest.raises(ValueError, match="SHA-256"):
        restore(tmp_path, spec, source)
    assert target.read_bytes() == b"existing different input"
    source.write_bytes(b"version https://git-lfs.github.com/spec/v1\n")
    with pytest.raises(ValueError, match="Git LFS"):
        restore(tmp_path, spec, source)


def test_upload_auth_and_size_checked_before_form_parsing(monkeypatch):
    import api_server

    monkeypatch.setattr(api_server, "API_KEY", "local-test-key")
    monkeypatch.setattr(api_server, "MAX_UPLOAD_BYTES", 1)
    client = TestClient(api_server.app)
    invalid_form = {"Content-Type": "multipart/form-data"}
    assert client.post("/verify-async", headers=invalid_form).status_code == 403
    headers = {**invalid_form, "X-API-Key": "local-test-key", "Content-Length": "400000"}
    assert client.post("/verify-async", headers=headers).status_code == 413
    headers = {"X-API-Key": "local-test-key", "Content-Type": "application/json"}
    assert client.post("/verify-async", headers=headers, content=b"{}").status_code == 415


def test_cross_origin_override_cannot_enable_remote_origins(monkeypatch):
    from api_server import loopback_origins

    monkeypatch.setenv("RADVERIFY_CORS_ORIGINS", "*,https://example.org,http://127.0.0.1:8501")
    assert loopback_origins() == ["http://127.0.0.1:8501"]
