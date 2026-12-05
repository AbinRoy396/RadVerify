from modules.verification_engine import VerificationEngine


def test_measurement_discrepancies_are_counted():
    engine = VerificationEngine()
    ai_findings = {
        "biometry": {
            "BPD": {"value": 45.0},
            "HC": {"value": 170.0},
            "AC": {"value": 150.0},
            "FL": {"value": 30.0},
        },
        "structures_detected": {},
    }
    doctor_findings = {
        "measurements": {
            "BPD": {"mentioned": False, "value": None},
            "HC": {"mentioned": False, "value": None},
            "AC": {"mentioned": False, "value": None},
            "FL": {"mentioned": False, "value": None},
        },
        "structures": {},
    }

    result = engine.verify(ai_findings, doctor_findings)
    assert result["discrepancy_counts"]["omissions"] == 4
    assert result["discrepancy_counts"]["mismatches"] == 0
    assert result["discrepancy_counts"]["overstatements"] == 0

def test_missing_measurement_evidence_does_not_create_discrepancy():
    engine = VerificationEngine()
    result = engine.verify(
        {"biometry": {"BPD": {"value": None}}, "structures_detected": {}},
        {"measurements": {"BPD": {"mentioned": True, "value": 45.0}}, "structures": {}},
    )
    comparison = result["measurement_comparisons"]["BPD"]
    assert comparison["evidence_status"] == "insufficient_image_evidence"
    assert comparison["doctor_value"] == 45.0
    assert result["discrepancy_counts"]["overstatements"] == 0
    assert result["risk_level"] == "unknown"
