# RadVerify 2.0.1

RadVerify is a local research application for fetal ultrasound plane classification, experimental image measurements and structured report evidence checks. The original RAVEN AI dashboard shares a loopback origin with FastAPI. Streamlit and CUDA classification are optional.

The selected Phase 3 EfficientNetV2-S achieved 91.29% historical six-class classification accuracy on 2,307 images and 86.76% on a previously evaluated 589-image three-class cohort. The frozen application comparison is recorded in [the consistency report](docs/release/CPU_CUDA_CONSISTENCY_REPORT.md). Clinical performance on adjudicated paired scans and reports is unknown.

![RAVEN AI dashboard before any case upload](docs/release/assets/raven-dashboard.png)

The source release excludes checkpoints, images, raw predictions and local case records. The dashboard can start without models and reports research inference as unavailable. Obtain authorized model files and verify them using the registry before using inference.

## Local workflow

1. Follow the [Windows setup and startup commands](docs/release/STARTUP_COMMANDS.md).
2. Open the original RAVEN AI dashboard at http://127.0.0.1:8000/ and enter the local operator key. Streamlit on port 8501 is optional.
3. Upload a de-identified image and report. Review the evidence states and download a PDF or JSON.
4. Use the [public-frame demonstration](docs/release/DEMO_PORTFOLIO.md) to see an experimental HC result alongside an independently determined verification status.

Experimentally produced HC, FL, BPD and AC do not supply verification evidence. Phase 4 improved near-OOD rejection while reducing historical and external classification accuracy. A Phase 3 OOD detector was previously evaluated with a different 224-pixel model/feature protocol and is not compatible with the selected 256-pixel checkpoint; the active application therefore discloses OOD gating as unavailable.

## Architecture

```mermaid
flowchart TD
    node0["Research operator"]
    node1["Original RAVEN dashboard"]
    node2["Authenticated loopback API"]
    node3["Analysis pipeline"]
    node4["Strict comparison"]
    node5["Optional research inference"]
    node6["Local exports"]
    node0 --> node1
    node1 --> node2
    node2 --> node3
    node3 --> node4
    node3 --> node5
    node3 --> node6
```

Windows setup uses Python 3.12 x64. CPU inference is supported. The CUDA profile uses the PyTorch CUDA 12.8 wheel and a compatible NVIDIA driver. The tested GPU was an RTX 4050. See the [installation and launch guide](docs/release/STARTUP_COMMANDS.md) for commands, model restoration, demo setup and tests.

## Repository guide

- [Model registry](config/model_registry.json) records checkpoint paths, SHA-256 digests, provenance and eligibility.
- [Reproduction and dataset cards](docs/release/REPRODUCIBILITY.md) index the manifests and frozen experiment outputs.
- [Technical report](docs/release/TECHNICAL_REPORT.md) describes the architecture, evaluations and limitations.
- [Manuscript draft](docs/release/MANUSCRIPT.md) and [publication preparation](docs/release/PUBLICATION.md) describe the research and outstanding declarations.
- [Security policy](SECURITY.md) describes local use and reporting.
- [Model restoration](docs/release/MODEL_RESTORATION_REPORT.md) covers checkpoint verification and distribution limits.

This repository is intended for research use on authorized, de-identified inputs. Checkpoints, source images and local results require separate authorized access.

## Verification and security

See [release clearance](docs/release/FINAL_CLEARANCE_REPORT.md), [benchmark results](docs/release/FINAL_BENCHMARK_REPORT.md), [dependency findings](docs/release/DEPENDENCY_SECURITY_REPORT.md), and [provenance and citations](docs/release/LICENSE_AND_PROVENANCE_AUDIT.md). The original layout is served from the same loopback origin as FastAPI. [Architecture source](docs/release/diagrams/architecture.mmd).

The source code is provided under the [MIT License](LICENSE). Cite the upstream datasets and methods listed in the [reproducibility guide](docs/release/REPRODUCIBILITY.md) when using this research software.
