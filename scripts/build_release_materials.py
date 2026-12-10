"""Build editable academic materials and vector figures from the research archive."""
import html
import os
import json
from pathlib import Path
import shutil

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Inches as DocxInches
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import CondPageBreak, Image as PDFImage, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

DOCS = Path("docs/release")
OUT = Path(os.getenv("RADVERIFY_ACADEMIC_OUTPUT", "output/radverify-release"))
FIGURES = OUT / "figures"


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def document(source):
    word = Document()
    styles = getSampleStyleSheet()
    styles["Normal"].leading = 13 if source.stem == "TECHNICAL_REPORT" else 14
    styles["Heading2"].keepWithNext = True
    flow = []
    table_rows = []

    def flush_table():
        if not table_rows:
            return
        word_table = word.add_table(rows=0, cols=len(table_rows[0]))
        word_table.style = "Light Shading Accent 1"
        for row in table_rows:
            for cell, value in zip(word_table.add_row().cells, row):
                cell.text = value
        pdf_table = Table([[Paragraph(html.escape(value), styles["Normal"]) for value in row]
                           for row in table_rows], repeatRows=1)
        pdf_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                      ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d5eaf1")),
                                      ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
        flow.extend([pdf_table, Spacer(1, 10)])
        table_rows.clear()

    for line in source.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("|"):
            if not set(line.strip()) <= set("|:- "):
                table_rows.append([column.strip() for column in line.strip("|").split("|")])
            continue
        flush_table()
        if not line.strip():
            continue
        if line == "## Abstract" and source.stem == "TECHNICAL_REPORT":
            word.add_page_break()
            flow.append(PageBreak())
        if line == "## VI. Ablations" and source.stem == "MANUSCRIPT":
            image_path = FIGURES / "classification.png"
            caption = "Fig. 1. Historical six-class benchmark (n=2,307). Original checkpoint training membership is unknown."
            word.add_picture(str(image_path), width=DocxInches(5.8))
            word.add_paragraph(caption)
            flow.extend([PDFImage(str(image_path), width=410, height=224),
                         Paragraph(caption, styles["Normal"]), Spacer(1, 10)])
        if line.startswith("#"):
            marker, text = line.split(" ", 1)
            word.add_heading(text, level=min(len(marker)-1, 2))
            style = styles["Title" if len(marker) == 1 else "Heading2"]
        else:
            text = line
            style = styles["Normal"]
            word.add_paragraph(text)
        para = Paragraph(html.escape(text), style)
        if line.startswith("#"):
            flow.append(CondPageBreak(40 if text == "References" else 70))
            para.keepWithNext = True
        flow.extend([para, Spacer(1, 6 if not line.startswith("[") else 4)])
    flush_table()
    stem = source.stem.lower()
    word.save(OUT / f"{stem}.docx")

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 9)
        canvas.setFillColor(colors.HexColor("#285063"))
        canvas.drawString(doc.leftMargin, 32, "RadVerify 2.0.1 | Research use")
        canvas.drawRightString(doc.pagesize[0]-doc.rightMargin, 32, str(doc.page))

    pdf = SimpleDocTemplate(str(OUT / f"{stem}.pdf"), leftMargin=48, rightMargin=48,
                            title=source.stem.replace("_", " ").title())
    pdf.build(flow, onFirstPage=footer, onLaterPages=footer)


def chart(name, categories, values, ylabel, title, maximum=None):
    fig, ax = plt.subplots(figsize=(8.4, 4.6), layout="constrained")
    bars = ax.bar(categories, values, color=["#255a72", "#347f8c", "#20764b", "#85744a"][:len(values)])
    ax.set(ylabel=ylabel, title=title)
    ax.set_ylim(0, maximum or max(values)*1.18)
    ax.bar_label(bars, fmt="%.2f", padding=4)
    ax.yaxis.grid(True, alpha=.28)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    for ext in ("png", "pdf"):
        fig.savefig(FIGURES / f"{name}.{ext}", dpi=300)
    plt.close(fig)


def figures():
    cpu = read_json("data/release/final_cpu.json")
    cuda = read_json("data/release/final_cuda.json")
    chart("latency", ["CPU", "CUDA classifier"], [cpu["warm_median_ms"]/1000, cuda["warm_median_ms"]/1000],
          "Warm end-to-end median (s)", "One public HC18 frame · three warm repeats")
    phase3 = read_json("data/phase3/frozen_classification_results.json")["historical"]
    phase4 = read_json("data/phase4/hierarchy_results.json")["historical"]
    original = read_json("data/phase2/core_original_test.json")
    candidate = read_json("data/phase2/core_candidate_test.json")
    chart("classification", ["Original", "Phase 2", "Phase 3", "Phase 4"],
          [100*record["accuracy"] for record in (original, candidate, phase3, phase4)], "Historical accuracy (%)",
          "Historical six-class classification · 2,307 images", 100)
    chart("ood", ["Phase 3 near", "Phase 4 near", "Phase 4 far"], [100*11/42, 100*17/42, 100],
          "Rejection rate (%)", "Near unsupported views (n=42) versus far proxies (n=450)", 112)
    fig, ax = plt.subplots(figsize=(9, 4), layout="constrained")
    labels = ["Abdomen", "Femur", "Cerebellum", "Skull", "Ventricles", "4-Chamber"]
    for offset, field, shade in ((-.16, "precision", "#255a72"), (.16, "recall", "#347f8c")):
        ax.bar([i+offset for i in range(len(labels))],
               [100*row[field] for row in phase3["per_class"].values()], .3,
               label=field.title(), color=shade)
    ax.set(xticks=range(len(labels)), xticklabels=labels, ylim=(0, 110), ylabel="Percent",
           title="Phase 3 historical class performance (n=2,307)")
    ax.legend(loc="lower right")
    for ext in ("png", "pdf"):
        fig.savefig(FIGURES / f"per_class.{ext}", dpi=300)
    plt.close(fig)
    originals = {
        "classification_confusion": "phase3",
        "classification_calibration": "phase3",
        "ood_curves": "phase3",
        "hc_bland_altman_historical": "phase3",
        "frozen_gradcam": "phase3",
        "cardiac_validation_overlay": "phase3",
        "hc_coverage_error": "phase4",
    }
    for name, phase in originals.items():
        shutil.copyfile(Path("data") / phase / f"{name}.png", FIGURES / f"{name}.png")


def deck():
    slides = [
        ("RadVerify 2.0.1", "Fetal ultrasound research and report evidence checks", None,
         "Introduce the research question. Distinguish anatomical benchmarks from clinical verification."),
        ("Problem and motivation", "A report number needs eligible and calibrated image evidence.", None,
         "A plausible ultrasound frame and report text are insufficient to verify a physical measurement."),
        ("Objectives", "Evaluate classification, domain transfer, OOD rejection and selective measurements.", None,
         "Explain the four experimental endpoints and the separate software verification endpoint."),
        ("Original system", "EfficientNet-B0 historical accuracy 45.77%. Original training membership unknown.", None,
         "Describe the provenance gap and avoid implying the benchmark is a clean comparison."),
        ("System architecture", "RAVEN dashboard → FastAPI → local pipeline → provenance, evidence and exports", "architecture.png",
         "Explain input validation, the asynchronous job store and experimental evidence routed apart from strict verification."),
        ("Dataset scope", "2,307 historical images · 589 external images · 160 historical HC18 images", None,
         "Historical labels span six classes. The external images cover only three brain labels and lack patient identifiers."),
        ("Classifier methodology", "EfficientNetV2-S · 256 pixels · grayscale RGB · TTA · temperature scaling", "classification_calibration.png",
         "Explain the development selection, handling of image shifts and calibration without changing the argmax."),
        ("Historical classification", "Phase 3 macro F1 0.920. External three-class accuracy 86.76%.", "classification.png",
         "Show the rounded-endpoint gain of 45.52 points and distinguish the exact difference of 45.51 points."),
        ("OOD findings", "Near rejection increased from 11/42 to 17/42. External accuracy declined.", "ood.png",
         "Far proxies pose an easier task. The hierarchy remains a research alternative."),
        ("Segmentation", "HC18 Phase 2 Dice 0.948 and IoU 0.911.", "cardiac_validation_overlay.png",
         "The visual is the separate cardiac validation experiment. Avoid attributing HC metrics to the cardiac image."),
        ("Biometric evidence", "Phase 4 HC gate retained 140/160 at 2.92 mm MAE.", "hc_coverage_error.png",
         "Explain calibration, ellipse geometry, disagreement and the conditional nature of selective error."),
        ("Report verification", "Supported measurement + adequate plane + valid scale + uncertainty", None,
         "Explain supported, conflicting and abstaining outcomes. The experimental branch cannot make verification decisions."),
        ("Explainable AI", "Grad-CAM visualizes features contributing to a chosen score.", "frozen_gradcam.png",
         "Discuss the distinction between model attribution and anatomical validation."),
        ("Application workspace", "Public HC18 frame and synthetic report text.", str(Path("output/radverify-release/frontend-2.0.1/analysis.png").resolve()),
         "Use the screenshot if available. Otherwise open the local workspace and follow the demonstration script."),
        ("Testing and security", "52 tests passed on each Windows profile. Loopback and transient results by default.", None,
         "Discuss test fixtures, restricted exports, case deletion and limitations of a single-user local deployment."),
        ("Computational performance", "One public frame repeated. Segmentation stays on CPU.", "latency.png",
         "Show cold and warm logs when asked. The sample does not establish throughput or population latency."),
        ("Limitations", "No independent six-class cohort or adjudicated clinical discrepancy dataset.", None,
         "Mention external three-class scope, near-OOD failures, and substantial external femur error."),
        ("Future work", "Prospective multicentre study with locked models and adjudication.", None,
         "Discuss prespecified endpoints, patient grouping, subgroup evaluation and interval validation."),
        ("Conclusion and questions", "Historical gains, quantified uncertainty, and conservative evidence checks.", None,
         "Close by stating clinical performance is unknown and invite questions about split and ground truth."),
    ]
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.33), Inches(7.5)
    details = {
        "RadVerify 2.0.1": ["[College] | [Department]", "[Team members] | [Guide]", "Research use only"],
        "Problem and motivation": ["Plane classification identifies candidate anatomy.",
                                   "Physical measurements need validated image coordinates and spacing.",
                                   "Report agreement requires evidence for the specific finding."],
        "Objectives": ["Compare frozen models on defined historical and external cohorts.",
                       "Quantify abstention where anatomical evidence is weak.",
                       "Expose the evidence behind each software outcome."],
        "Original system": ["EfficientNet-B0 checkpoint retained for historical comparison.",
                            "Training membership cannot be reconstructed from available records."],
        "Dataset scope": ["Historical taxonomy spans six fetal anatomy classes.",
                          "External evaluation covers only three brain labels.",
                          "HC18 uses source-calibrated contour annotations."],
        "Report verification": ["Supported, conflicting, uncertain or unverifiable findings.",
                                "Experimental HC evidence is kept outside the strict comparison."],
        "Testing and security": ["Regression, asynchronous behavior and export coverage.",
                                 "Browser demonstration uses a public HC18 frame and synthetic report.",
                                 "Local secret, transient results and explicit opt-in for external explanation."],
        "Limitations": ["42 near-OOD examples yield imprecise rejection estimates.",
                        "External three-class images lack patient identifiers.",
                        "FL error and HC interval undercoverage constrain biometric claims."],
        "Future work": ["Prespecify endpoints and lock classifier, calibration and rejection policy.",
                        "Evaluate patient-level performance and subgroup coverage.",
                        "Collect expert-adjudicated paired scans and reports."],
        "Conclusion and questions": ["91.29% historical six-class accuracy.",
                                     "86.76% external three-class accuracy.",
                                     "Clinical discrepancy performance remains unknown."],
    }
    for title, content, figure, notes in slides:
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = RGBColor.from_string("F2F6F8")
        for value, pos, size, color in ((title, .65, 34, "11374A"), (content, 1.58, 21, "285063")):
            frame = slide.shapes.add_textbox(Inches(.69), Inches(pos), Inches(11.9), Inches(.76)).text_frame
            frame.paragraphs[0].text = value
            frame.paragraphs[0].font.size = Pt(size)
            frame.paragraphs[0].font.color.rgb = RGBColor.from_string(color)
        path = FIGURES / figure if figure else None
        if path and path.exists():
            from PIL import Image
            with Image.open(path) as original:
                width, height = original.size
            display_width = min(10.9, 4.8*width/height)
            slide.shapes.add_picture(str(path), Inches((13.33-display_width)/2), Inches(2.43),
                                     width=Inches(display_width))
        if title in details:
            frame = slide.shapes.add_textbox(Inches(.76), Inches(2.63), Inches(11.9), Inches(3.9)).text_frame
            for index, detail in enumerate(details[title]):
                paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
                paragraph.text = detail
                paragraph.font.size = Pt(23)
                paragraph.font.color.rgb = RGBColor.from_string("11374A")
                paragraph.space_after = Pt(21)
        slide.notes_slide.notes_text_frame.text = notes
    prs.save(OUT / "radverify-defense.pptx")


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    figures()
    for name in ("TECHNICAL_REPORT", "MANUSCRIPT", "VIVA"):
        document(DOCS / f"{name}.md")
    deck()


if __name__ == "__main__":
    main()
