# RadVerify 2.0

RadVerify is a local research application for fetal ultrasound plane classification, experimental image measurements and structured report evidence checks. It runs on Windows with FastAPI and Streamlit and supports optional CUDA classification.

The preferred EfficientNetV2-S achieved 91.29% accuracy on a historical six-class test, compared with 45.77% for the original checkpoint. Historical training membership for the original checkpoint is unknown. Accuracy was 86.76% on a separate 589-image three-class brain cohort. These are image classification results. Clinical performance on adjudicated paired scans and reports is unknown.

## Local workflow

1. Follow the [Windows setup and startup commands](docs/release/DEPLOYMENT.md).
2. Open the research workspace at http://127.0.0.1:8501 after setting the same local API key for both services.
3. Upload a de-identified image and report. Review the evidence states and download a PDF or JSON.
4. Use the [public-frame demonstration](docs/release/DEMO_PORTFOLIO.md) to see an experimental HC result alongside an independently determined verification status.

Experimentally produced HC, FL, BPD and AC do not supply verification evidence. Phase 4 improved near-OOD rejection while reducing historical and external classification accuracy. The preferred classifier has no validated integrated OOD gate.

## Repository guide

- [Model registry](config/model_registry.json) records checkpoint paths, SHA-256 digests, provenance and eligibility.
- [Reproduction and dataset cards](docs/release/REPRODUCIBILITY.md) index the manifests and frozen experiment outputs.
- [Technical report](docs/release/TECHNICAL_REPORT.md) describes the architecture, evaluations and limitations.
- [Manuscript draft](docs/release/MANUSCRIPT.md) and [publication preparation](docs/release/PUBLICATION.md) describe the research and outstanding declarations.
- [Security policy](SECURITY.md) describes local use and reporting.

This repository is intended for research use on authorized, de-identified inputs. Checkpoints, source images and local results require separate authorized access.
