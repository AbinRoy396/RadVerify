"""Local research workspace backed by the same authenticated verification API."""
import base64
import os
from io import BytesIO

from PIL import Image

import requests
import streamlit as st

from research_dashboard import main as analytics


API = f"http://127.0.0.1:{int(os.getenv("RADVERIFY_API_PORT", "8000"))}"


def request(method, path, **options):
    response = requests.request(method, API + path, headers={"X-API-Key":os.getenv("RADVERIFY_API_KEY","")},
                                timeout=12, **options)
    response.raise_for_status()
    return response


def workspace():
    st.set_page_config(page_title="RadVerify research workspace", layout="wide")
    section=st.sidebar.radio("Workspace", ["New analysis", "History", "Research analytics", "Model registry", "Settings", "About"])
    if section=="Research analytics":
        analytics(configure_page=False)
        return
    try:
        runtime = request("GET", "/runtime").json()
        device_label = runtime["gpu_name"] if runtime["inference_device"] == "cuda" else "CPU"
        st.sidebar.caption(f"Classifier device: {device_label}")
        st.sidebar.caption(f"Phase 3 checkpoint: {'ready' if runtime['checkpoint_ready'] else 'unavailable'}")
        st.sidebar.caption("OOD gate: unavailable")
    except (requests.RequestException, KeyError):
        runtime = None
        st.sidebar.warning("Classifier runtime status unavailable.")
    st.title("RadVerify")
    st.caption("Research use only. Clinical verification performance has not been established.")
    if runtime and not runtime["checkpoint_ready"]:
        st.warning("The registered Phase 3 checkpoint is missing or failed integrity verification. Classification is unavailable.")
    if section=="About":
        st.write("Experimental models show candidate image evidence. Verification decisions require independently supported measurements and uncertainty.")
        return
    if section == "History":
        try:
            cases = request("GET", "/history").json()
            if cases:
                st.dataframe([{"Case": row["id"], "Created": row["created_at"]} for row in cases])
                case_id = st.selectbox("Retained case", [row["id"] for row in cases])
                if st.checkbox("Confirm permanent removal of this retained case") and st.button("Delete retained case"):
                    request("DELETE", f"/case/{case_id}")
                    st.rerun()
            else:
                st.info("No retained cases. Persistent case storage is disabled by default.")
        except requests.RequestException:
            st.error("History is unavailable from the local API.")
        return
    if section == "Settings":
        st.write("The workspace connects to a loopback API using the local environment key.")
        st.caption("Configure persistence and external explanations on the API process before starting it.")
        return
    if section=="Model registry":
        try:
            st.json(request("GET","/models").json())
        except requests.RequestException:
            st.error("The local API is unavailable or its access key does not match.")
        return
    scan=st.file_uploader("Ultrasound frame",type=["png","jpg","jpeg","bmp","tiff","dcm"])
    report_file=st.file_uploader("Report text file",type=["txt"])
    report=st.text_area("Radiology report",max_chars=50000)
    research=st.checkbox("Run experimental image inference",value=True)
    reviewed=st.checkbox("I reviewed this frame for suitability as a standard head circumference plane",
                         disabled=not research)
    consent=st.checkbox("Allow Gemini to receive a limited structured summary of research findings")
    if st.button("Start analysis",disabled=scan is None):
        try:
            text=report_file.getvalue().decode("utf-8-sig") if report_file is not None else report
            created=request("POST","/verify-async",files={"scan":(scan.name,scan.getvalue(),scan.type)},
                            data={"report":text,"research_mode":str(research).lower(),
                                  "plane_reviewed":str(reviewed).lower(),
                                  "consent_explanation":str(consent).lower()}).json()
            st.session_state["research_job"]=created["job_id"]
            st.session_state["research_original"] = None if scan.name.lower().endswith(".dcm") else scan.getvalue()
        except (UnicodeError,requests.RequestException):
            st.error("The local API could not start analysis. Check the scan and report format.")
    job_id=st.session_state.get("research_job")
    if not job_id:
        return
    left,right=st.columns(2)
    left.button("Refresh analysis status")
    if right.button("Delete analysis"):
        try:
            request("DELETE",f"/verify-async/{job_id}")
            st.session_state.pop("research_job",None)
            st.session_state.pop("research_original",None)
            st.rerun()
        except requests.RequestException:
            st.error("Unable to delete this analysis.")
            return
    try:
        job=request("GET",f"/verify-async/{job_id}").json()
    except requests.RequestException:
        st.info("The analysis is unavailable. Completed results expire from local memory.")
        return
    st.write(f"Analysis status {job['status']}")
    if job["status"]!="completed":
        st.caption(job.get("error") or "Refresh to retrieve the latest status.")
        return
    result=job["result"]
    original = st.session_state.get("research_original")
    opacity = 1.0
    if original:
        st.image(original, caption="Original upload")
        opacity = st.slider("Visualization opacity", 0.0, 1.0, 1.0, 0.05)
    if result.get("enhanced_png_base64"):
        st.image(base64.b64decode(result["enhanced_png_base64"]), caption="Processed image")
    st.subheader("Image and processing evidence")
    st.json(result.get("stage_evidence", {}), expanded=False)
    verification=result.get("verification_results",{})
    st.subheader("Verification evidence")
    with st.expander("Original report statement"):
        st.text((result.get("doctor_findings") or {}).get("raw_text", ""))
    st.table([{"Finding":key,"Status":row.get("finding_status"),"Report (mm)":row.get("doctor_value"),
               "Image (mm)":row.get("ai_value"),"Interval (mm)":row.get("measurement_interval_mm"),
               "Reason":str(row.get("reason") or "").replace("_"," ")}
              for key,row in verification.get("measurement_comparisons",{}).items()])
    for key,stage in result.get("research",{}).items():
        with st.expander({"classification":"Experimental classification","hc":"Experimental head circumference",
                          "ood":"Out-of-distribution assessment"}.get(key,key)):
            st.json({name:value for name,value in stage.items() if not name.endswith("_base64") and name not in {"contour_xy","ellipse_xy"}})
            for field,caption in (("grad_cam_png_base64","Model attention"),("overlay_png_base64","Research overlay"),
                                  ("mask_png_base64","Research segmentation mask")):
                if field in stage:
                    visualization = base64.b64decode(stage[field])
                    if original and opacity < 1 and field != "mask_png_base64":
                        with Image.open(BytesIO(visualization)) as overlay, Image.open(BytesIO(original)) as source:
                            visualization = Image.blend(source.convert("RGB").resize(overlay.size),
                                                        overlay.convert("RGB"), opacity)
                    st.image(visualization, caption=caption)
    visuals=st.checkbox("Include experimental visualizations in PDF export")
    try:
        for kind,mime in (("json","application/json"),("pdf","application/pdf")):
            data=request("GET",f"/verify-async/{job_id}/export/{kind}",params={"include_visuals":visuals}).content
            st.download_button(f"Download {kind.upper()}",data,file_name=f"radverify.{kind}",mime=mime)
    except requests.RequestException:
        st.warning("An export is temporarily unavailable.")


if __name__=="__main__":
    workspace()
