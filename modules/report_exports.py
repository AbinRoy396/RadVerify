"""Portable local exports with a minimal default disclosure."""
from datetime import datetime, timezone
import base64
from html import escape
from io import BytesIO


def payload(result):
    findings=result.get("verification_results",{}).get("measurement_comparisons",{})
    research=result.get("research",{})
    public_research={}
    for stage,values in research.items():
        public_research[stage]={k:v for k,v in values.items() if k not in {
            "grad_cam","overlay","mask","contour_xy","ellipse_xy"} and not k.endswith("_png_base64")}
    return {"schema_version":1,"analysis_id":result.get("request_id"),
            "created_at":result.get("created_at"),"research_use":result.get("research_use_notice"),
            "scan":result.get("scan_info"),"evidence_context":result.get("verification_results",{}).get("evidence_context"),
            "findings":findings,"research":public_research,
            "limitations":"Clinical verification performance has not been established. Experimental measurements cannot authorize discrepancies."}


def pdf(result, *, include_visuals=False):
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, Image as PDFImage

    report=payload(result)
    stream=BytesIO()
    styles=getSampleStyleSheet()
    elements=[Paragraph("RadVerify 2.0",styles["Title"]),
              Paragraph("Research analysis report",styles["Heading2"])]
    def line(content):
        elements.append(Paragraph(escape(str(content)),styles["BodyText"]))
    line(f"Analysis {report['analysis_id'] or 'session'}")
    line(report["created_at"] or datetime.now(timezone.utc).isoformat())
    line(report["research_use"] or "Research use only.")
    context=report["evidence_context"] or {}
    scan=report.get("scan") or {}
    line(f"Scan {scan.get('format','unavailable')} | dimensions {scan.get('size','unavailable')}")
    line(f"Classifier version {context.get('classifier_version') or 'unavailable'}")
    line(f"Image quality {context.get('image_quality') or 'unavailable'}")
    elements.extend([Spacer(1,12),Paragraph("Biometric report findings",styles["Heading2"])])
    rows=[["Finding","Report (mm)","Image (mm)","Evidence status"]]
    for name,item in report["findings"].items():
        rows.append([name,str(item.get("doctor_value") or "Unavailable"),str(item.get("ai_value") or "Unavailable"),
                     str(item.get("finding_status") or "unverifiable").replace("_"," ").capitalize()])
    table=Table(rows,repeatRows=1,colWidths=[60,95,95,180])
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#16344a")),
                               ("TEXTCOLOR",(0,0),(-1,0),colors.white),
                               ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#edf3f6")]),
                               ("BOTTOMPADDING",(0,0),(-1,-1),8)]))
    elements.append(table)
    for name,item in report["findings"].items():
        if item.get("reason"):
            line(f"{name} | {item['reason'].replace('_',' ')}")
    for title,key in (("Experimental plane classification","classification"),("Experimental head circumference","hc")):
        stage=report["research"].get(key)
        if stage:
            elements.append(Paragraph(title,styles["Heading2"]))
            for field in ("status","label","confidence","estimate_mm","interval_mm","model_disagreement_mm","reason","model_sha256"):
                if stage.get(field) is not None:
                    line(f"{field.replace('_',' ')} | {stage[field]}")
    if include_visuals:
        for stage,key,caption in (("classification","grad_cam_png_base64","Model attention, exploratory"),
                                  ("hc","overlay_png_base64","Research contour and fitted ellipse")):
            item=result.get("research",{}).get(stage,{}).get(key)
            if item:
                visual=PDFImage(BytesIO(base64.b64decode(item,validate=True)))
                factor=min(420/visual.imageWidth,230/visual.imageHeight)
                visual.drawWidth=visual.imageWidth*factor
                visual.drawHeight=visual.imageHeight*factor
                elements.extend([Paragraph(caption,styles["Heading2"]),visual])
    elements.append(Paragraph("Limitations",styles["Heading2"]))
    line(report["limitations"])
    SimpleDocTemplate(stream,title="RadVerify research analysis",author="RadVerify").build(elements)
    return stream.getvalue()
