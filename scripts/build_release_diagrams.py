"""Render diagrams of the implemented release from a compact edge list."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from scripts.build_release_materials import DOCS, FIGURES

DIAGRAMS = {
    "architecture": ("System architecture", [
        ("Research operator", "Original RAVEN dashboard"), ("Original RAVEN dashboard", "Authenticated loopback API"),
        ("Authenticated loopback API", "Analysis pipeline"), ("Analysis pipeline", "Strict comparison"),
        ("Analysis pipeline", "Optional research inference"), ("Analysis pipeline", "Local exports")]),
    "data-flow": ("Data flow", [
        ("Upload and report", "Validated input"), ("Validated input", "Image pixels"), ("Validated input", "Report fields"),
        ("Image pixels", "Image evidence"), ("Report fields", "Finding comparisons"), ("Image evidence", "Finding comparisons"),
        ("Finding comparisons", "Minimal JSON and PDF")]),
    "use-cases": ("Operator use cases", [
        ("Research operator", "Submit scan and report"), ("Research operator", "Refresh job status"),
        ("Research operator", "Inspect research evidence"), ("Research operator", "Review model metadata"),
        ("Research operator", "Export or delete analysis")]),
    "activity": ("Analysis activity", [
        ("Validate input", "Queue job"), ("Queue job", "Decode and enhance"), ("Decode and enhance", "Parse report"),
        ("Parse report", "Evaluate evidence"), ("Evaluate evidence", "Report findings"),
        ("Evaluate evidence", "Abstain where evidence is insufficient")]),
    "sequence": ("Asynchronous request sequence", [
        ("Browser upload", "API queues and returns job ID"), ("API queues and returns job ID", "Worker runs pipeline"),
        ("Worker runs pipeline", "Browser polls job"), ("Browser polls job", "API returns result"),
        ("API returns result", "Browser requests download or deletion")]),
    "components": ("Application components", [
        ("API server", "Case database"), ("API server", "Export formatter"), ("API server", "RadVerify pipeline"),
        ("RadVerify pipeline", "Report parser"), ("RadVerify pipeline", "Image evidence and comparison"),
        ("RadVerify pipeline", "Research inference and registry")]),
    "deployment": ("Local Windows deployment", [
        ("Original RAVEN browser dashboard", "FastAPI port 8000"), ("Optional Streamlit port 8501", "FastAPI port 8000"),
        ("FastAPI port 8000", "CPU runtime"), ("FastAPI port 8000", "Optional CUDA classifier"),
        ("FastAPI port 8000", "Local artifact storage")]),
    "training": ("Classifier training and evaluation", [
        ("Source data and metadata", "Manifest and grouped split"), ("Manifest and grouped split", "Train development models"),
        ("Train development models", "Select checkpoint"), ("Select checkpoint", "Freeze configuration"),
        ("Freeze configuration", "Historical and external evaluation")]),
    "inference": ("Research inference", [
        ("Decoded ultrasound frame", "Grayscale resize and TTA"), ("Grayscale resize and TTA", "EfficientNetV2-S and Grad-CAM"),
        ("Decoded ultrasound frame", "Review and physical scale"), ("Review and physical scale", "Dual HC segmentation"),
        ("Dual HC segmentation", "Disagreement gate"), ("Disagreement gate", "Research estimate or abstention")]),
    "verification": ("Strict verification", [
        ("Parsed report value", "Evidence eligibility"), ("Supported independent image evidence", "Evidence eligibility"),
        ("Evidence eligibility", "Compare with uncertainty"), ("Evidence eligibility", "Abstain if unsupported"),
        ("Compare with uncertainty", "Per-finding outcome")]),
    "storage": ("Local storage", [
        ("Job ID", "Process-local status and result"), ("Case ID with retention", "SQLite case metadata and findings"),
        ("Case ID with retention", "Local upload and enhanced image"), ("Model ID", "Registry metadata and checksum")]),
}


def render(key, title, edges):
    nodes = list(dict.fromkeys(node for edge in edges for node in edge))
    ids = {node: f"node{index}" for index, node in enumerate(nodes)}
    lines = ["flowchart TD"]
    lines += [f'    {ids[node]}["{node}"]' for node in nodes]
    lines += [f"    {ids[start]} --> {ids[end]}" for start, end in edges]
    (DOCS / "diagrams" / f"{key}.mmd").write_text("\n".join(lines) + "\n", encoding="utf-8")
    ranks = dict.fromkeys(nodes, 0)
    for start, end in edges:
        ranks[end] = max(ranks[end], ranks[start] + 1)
    fig, ax = plt.subplots(figsize=(9, 4.6), layout="constrained")
    ax.set(xlim=(0, 1), ylim=(0, 1), title=title)
    ax.axis("off")
    positions = {}
    for rank in range(max(ranks.values())+1):
        row = [node for node in nodes if ranks[node] == rank]
        for index, node in enumerate(row):
            x = (index + 1) / (len(row) + 1)
            y = 0.92 - 0.82 * rank / max(1, max(ranks.values()))
            positions[node] = (x, y)
            ax.text(x, y, node, ha="center", va="center", fontsize=9, zorder=3,
                    bbox={"boxstyle": "round,pad=0.35", "fc": "#e4f1f3", "ec": "#255a72"})
    for start, end in edges:
        ax.annotate("", xy=positions[end], xytext=positions[start], zorder=2,
                    arrowprops={"arrowstyle": "->", "color": "#255a72", "shrinkA": 9, "shrinkB": 12})
    for suffix in ("png", "svg"):
        fig.savefig(FIGURES / f"{key}.{suffix}", dpi=300)
    plt.close(fig)


def main():
    (DOCS / "diagrams").mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    for key, (title, edges) in DIAGRAMS.items():
        render(key, title, edges)


if __name__ == "__main__":
    main()
