"""Local, read-only access to RadVerify research results and evidence examples."""
import json
from pathlib import Path

import streamlit as st

DATA=Path(__file__).resolve().parent/"data"


def read(phase,name):
    file=DATA/phase/name
    return json.loads(file.read_text(encoding="utf-8-sig")) if file.is_file() else None


def visual(phase,name,caption):
    file=DATA/phase/name
    if file.is_file():
        st.image(str(file),caption=caption)


def main(*, configure_page=True):
    if configure_page:
        st.set_page_config(page_title="RadVerify research evaluation", layout="wide")
    st.title("RadVerify research evaluation")
    st.caption("Research use only. The evaluated cohorts do not establish clinical verification performance.")
    classification,ood,biometry,evidence=st.tabs(["Classification","Image rejection","Biometry","Evidence"])
    with classification:
        phase3=read("phase3","frozen_classification_results.json")
        phase4=read("phase4","hierarchy_results.json")
        original = read("phase2", "core_original_test.json")
        candidate = read("phase2", "core_candidate_test.json")
        if all((original, candidate, phase3, phase4)):
            st.table([
                {"Model": "Original checkpoint", "Historical six-class": f"{original['accuracy']:.2%}"},
                {"Model": "Phase 2 candidate", "Historical six-class": f"{candidate['accuracy']:.2%}"},
                {"Model":"Phase 3 frozen classifier","Historical six-class":f"{phase3['historical']['accuracy']:.2%}",
                 "Previously evaluated external brain planes":f"{phase3['external']['accuracy']:.2%}"},
                {"Model":"Phase 4 hierarchy candidate","Historical six-class":f"{phase4['historical']['accuracy']:.2%}",
                 "Previously evaluated external brain planes":f"{phase4['external_brain_historical']['accuracy']:.2%}"},
            ])
        if phase3:
            st.table([{"Class": name, "Precision": f"{row['precision']:.2%}",
                       "Recall": f"{row['recall']:.2%}", "Support": int(row["support"])}
                      for name, row in phase3["historical"]["per_class"].items()])
        st.caption("Historical training membership for the original checkpoint is unknown.")
        visual("phase3", "classification_calibration.png", "Phase 3 reliability plot")
        visual("phase3","classification_confusion.png","Phase 3 frozen model confusion matrices")
        visual("phase3","frozen_gradcam.png","Research saliency example")
    with ood:
        prior=read("phase3","ood_evaluation.json")
        later=read("phase4","hierarchy_results.json")
        if prior and later:
            prior_score=prior["methods"][prior["selected_on_development"]]
            st.table([
                {"Model":"Phase 3 combined gate","Unsupported brain rejection":f"{prior_score['per_ood_group_rejection']['other_brain_plane']:.2%}",
                 "Known-plane acceptance":f"{prior_score['valid_acceptance']:.2%}"},
                {"Model":"Phase 4 hierarchy","Unsupported brain rejection":f"{later['near_ood']['rejection']:.2%}",
                 "Known-plane acceptance":f"{later['historical_valid_acceptance']:.2%}"},
            ])
        if prior and later:
            st.caption("The Phase 4 candidate rejected 450 of 450 far proxies. Its near rejection was 17 of 42.")
        visual("phase3","ood_curves.png","Phase 3 OOD ROC and precision-recall curves")
    with biometry:
        visual("phase4","hc_coverage_error.png","Historical HC error across acceptance thresholds")
        visual("phase3", "hc_bland_altman_historical.png", "Historical HC Bland?Altman plot")
        st.caption("External FL and the BPD and AC experiments remain outside verification.")
        visual("phase3","cardiac_validation_overlay.png","Original frame and research segmentation overlay")
        for label,file in (("Head circumference uncertainty","hc_uncertainty_results.json"),
                           ("Femur domain audit","fl_domain_audit.json")):
            data=read("phase4",file)
            if data:
                with st.expander(label):
                    st.json(data)
    with evidence:
        st.write("A verification result requires a valid image, a suitable plane, calibrated anatomical evidence and a measurement uncertainty interval.")
        st.table([
            {"Finding status":"Verified","Evidence":"The measurement interval fits inside the report tolerance."},
            {"Finding status":"Discrepancy detected","Evidence":"The complete interval falls outside the report tolerance."},
            {"Finding status":"Uncertain","Evidence":"The interval crosses a tolerance boundary or the report is ambiguous."},
            {"Finding status":"Unverifiable","Evidence":"Required anatomical evidence, calibration or a report value is missing."},
        ])
        st.write("An independent six-class patient cohort and adjudicated paired scan/report cases are unavailable.")
        st.write("See the local reproducibility report for dataset provenance, selection and software test scope.")
        frozen=read("phase4","hierarchy_frozen.json")
        if frozen:
            with st.expander("Frozen research model and thresholds"):
                st.json(frozen)


if __name__=="__main__":
    main()
