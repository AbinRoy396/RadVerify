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
from modules.research_inference import head_circumference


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
