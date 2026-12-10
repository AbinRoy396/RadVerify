"""Synthetic perturbations exercise software behavior, with no clinical study claims."""
import pytest

from modules.nlp_parser import NLPParser
from modules.verification_engine import VerificationEngine


@pytest.mark.parametrize(
    "report_text,bounds,override,expected",
    [
        ("Head circumference: 17.5 cm.", (173,177), {}, "verified"),
        ("HC: 150 mm.", (173,177), {}, "discrepancy_detected"),
        ("HC: 170 mm.", (173,177), {}, "uncertain"),
        ("HC: 175 mm.", None, {}, "uncertain"),
        ("HC: 150 mm.", (173,177), {"standard_plane":False}, "unverifiable"),
        ("HC: 150 mm.", (173,177), {"calibrated":False}, "unverifiable"),
        ("HC: 150 mm.", (173,177), {"segmentation":False}, "unverifiable"),
        ("HC: 150 mm.", (173,177), {"measurement_accepted":False}, "unverifiable"),
        ("HC: 150 mm.", (173,177), {"model_version":None}, "unverifiable"),
        ("HC: 175 mm. HC: 150 mm.", (173,177), {}, "uncertain"),
        ("No reliable HC: 150 mm.", (173,177), {}, "unverifiable"),
        ("HC: 150 mm.", (173,177), {"valid_image":False}, "unverifiable"),
    ],
)
def test_perturbed_report_uses_evidence_before_discrepancy(report_text,bounds,override,expected):
    evidence={"valid_image":True,"fetal_ultrasound":True,"standard_plane":True,"calibrated":True,
              "segmentation":True,"model_version":"synthetic-fixture","measurement_accepted":True,
              "interval_mm":bounds,**override}
    image={"evidence_schema":"phase4","biometry":{"HC":{"value":175.0,"unit":"mm","evidence":evidence}}}
    doctor=NLPParser().parse_report(report_text)
    result=VerificationEngine().verify(image,doctor)
    comparison=result["measurement_comparisons"]["HC"]
    assert comparison["finding_status"] == expected
    assert result["discrepancy_counts"]["mismatches"] == (expected == "discrepancy_detected")
    assert set(row["finding_status"] for row in result["measurement_comparisons"].values()) <= {
        "verified","discrepancy_detected","uncertain","unverifiable"
    }


def test_classifier_score_without_validated_plane_does_not_verify_report():
    result=VerificationEngine().verify(
        {"evidence_schema":"phase4","structures_detected":{"brain":{"skull":{"present":True,"confidence":.99}}}},
        {"structures":{"brain":{"skull":{"negated":True}}}},
    )
    assert result["structure_comparisons"]["brain"]["skull"]["finding_status"]=="uncertain"
    assert result["discrepancy_counts"]["mismatches"]==0
