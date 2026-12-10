"""Deterministic evidence checks for calibrated biometric comparisons."""
from math import isfinite


def positive(value):
    return isinstance(value,(int,float)) and not isinstance(value,bool) and isfinite(value) and value>0


def assess_measurement(parameter, image, report, tolerance):
    """Compare the uncertainty interval against the report's tolerance band."""
    evidence=image.get("evidence") or {}
    value=image.get("value")
    reference=report.get("value")
    kind="segmentation" if parameter in {"HC","AC"} else "landmarks"
    for field in ("valid_image","fetal_ultrasound","standard_plane","calibrated",kind):
        if evidence.get(field) is not True:
            return "unverifiable",f"missing_or_unsuitable_{field}"
    if not evidence.get("model_version"):
        return "unverifiable","missing_model_version"
    if evidence.get("measurement_accepted") is not True:
        return "unverifiable","measurement_method_unaccepted"
    if not positive(value) or image.get("unit")!="mm":
        return "unverifiable","missing_image_measurement"
    if report.get("uncertain"):
        return "uncertain","report_measurement_uncertain"
    if not positive(reference) or report.get("unit","mm")!="mm":
        return "unverifiable","missing_report_measurement"
    bounds=evidence.get("interval_mm")
    if (not isinstance(bounds,(list,tuple)) or len(bounds)!=2 or not all(map(positive,bounds))
            or not bounds[0]<=value<=bounds[1]):
        return "uncertain","measurement_uncertainty_unavailable"
    low,high=reference-tolerance,reference+tolerance
    if bounds[1]<low or bounds[0]>high:
        return "discrepancy_detected","interval_outside_report_tolerance"
    if low<=bounds[0] and high>=bounds[1]:
        return "verified","interval_within_report_tolerance"
    return "uncertain","interval_overlaps_tolerance_boundary"
