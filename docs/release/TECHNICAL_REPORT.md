# RadVerify 2.0.1
## Technical project report

[College] · [Department] · [Guide] · [Team members] · [Academic year]

## Abstract

RadVerify is a local research application for fetal ultrasound plane classification and structured evidence checks against report text. The selected model achieved 91.29% accuracy on a historical six-class benchmark and 86.76% on a separate three-class source. Experimental head circumference estimates expose uncertainty and remain separate from verification decisions. Clinical discrepancy detection remains unevaluated.

## Introduction

Ultrasound plane recognition is a prerequisite to many fetal measurements. An image classifier can identify a candidate plane, while a report comparison requires physical calibration, suitable image evidence and uncertainty in the measurement.

## Problem statement

A visually plausible scan and a parsed number are insufficient to confirm that a fetal measurement in a report agrees with the image. The system needs explicit findings for missing or unsupported evidence.

## Objectives

Improve fetal plane classification on the available benchmark, quantify generalization and rejection behavior, investigate selective measurements, and preserve evidence boundaries in a reproducible local workflow.

## Existing system

The original EfficientNet-B0 checkpoint obtained 45.77% on the historical benchmark. Its training membership could not be verified. Its performance may depend on historical dataset composition and does not establish a leakage-free baseline.

## Proposed system

FastAPI serves the original RAVEN AI dashboard and its authenticated analysis routes from the same loopback origin. Streamlit remains an optional research workspace. The experimental engine exposes model provenance, Grad-CAM and HC evidence. Strict comparisons depend on separate evidence requirements.

## Literature review

Burgos-Artizzu et al. study plane recognition on a multi-site fetal ultrasound dataset. EfficientNetV2 and ConvNeXt provide established classifier backbones. U-Net families provide segmentation architectures, while temperature scaling and maximum confidence rejection are established calibration and OOD baselines. See the manuscript bibliography for sources.

## Requirements analysis

The system accepts a de-identified ultrasound frame and a UTF-8 report, exposes progress and explicit evidence status, validates registered checkpoints, and exports structured findings. Local execution, opt-in persistence and research-only experimental outputs are core constraints.

## Feasibility study

A Windows workstation with an RTX 4050 can run the selected classifier. The two TensorFlow segmentation models run on CPU. The integrated benchmark measures repeated execution on one public example, so throughput, concurrency and population latency remain uncharacterized.

## System architecture

The original dashboard sends authenticated requests directly to its same-origin FastAPI service. The optional Streamlit workspace can call the same API. The API validates inputs and dispatches native inference through a process-local lock. The pipeline decodes images, parses reports, routes optional experimental evidence and produces strict comparison results. See diagrams/ for editable views.

## Dataset description

The historical benchmark uses six anatomical labels across Fetal Planes DB and exact FOCUS mappings. The external Romanian subset covers three brain views. HC18 supplies head contours and physical scale. External FL and ACOUSLIC AC are separate experiments with different endpoints. Population and reference standards vary across sources.

## Data preprocessing

The selected classifier converts frames to grayscale RGB, stretches to 256×256 and normalizes to ImageNet statistics. Three translated views are aggregated before calibrated probabilities are computed. Hash-based duplicate audits and patient grouping were applied where identifiers or duplicate evidence were supplied.

## Model architecture

The preferred experimental checkpoint uses EfficientNetV2-S. EfficientNet-B0 is retained for historical comparison and rollback. ConvNeXt and higher input resolutions appear in the development experiments. A hierarchical head and shared encoder form a separate experimental alternative.

## Training methodology

Checkpoint selection used development results and frozen selection records. Source partitioning and patient grouping depend on available metadata. Original checkpoint training provenance is unknown. Exact commands and manifests are indexed in REPRODUCIBILITY.md.

## OOD detection

Phase 4 rejected 17 of 42 near-OOD examples and all 450 far-OOD proxies at the selected operating point. The Phase 3 comparison rejected 11 of 42 near examples. Remaining near errors and cohort scope prevent using these scores as an integrated verification gate.

## Segmentation methodology

The HC18 study evaluated U-Net and Attention U-Net. The earlier HC18 segmentation experiment reported mean Dice 0.948 and IoU 0.911. Cardiac masks and AC segmentation were explored on their own datasets and resolutions.

## Biometric measurement methodology

HC uses physical pixel spacing and fitted ellipse geometry. The dual-model gate uses model disagreement and a calibration-derived interval. The historical HC18 gate retained 140/160 cases at 2.92 mm MAE. Interval coverage was 85.00% for retained cases and 85.53% before gating among geometrically measurable cases. FL, BPD and AC automated values are withheld from strict verification.

## Medical report parsing

The parser extracts supported measurement names and units from report text. It normalizes measurements to millimetres where possible. Missing or ambiguous values do not generate image evidence. The optional explanation service requires server enablement and explicit consent.

## Verification algorithm

The comparison engine requires an eligible report value, image evidence, suitable anatomical context, calibrated spacing and supported uncertainty. Findings are emitted per field. Experimental HC outputs stay outside the verification input.

## Explainable AI

Grad-CAM provides a relative spatial map of features used for a selected label. A focused heatmap does not verify anatomy, measurement quality or the correctness of a report.

## Frontend and backend implementation

The research workspace offers asynchronous requests, visual evidence, registered model metadata, historical analytics and local reports. The API also supports deletion and limited-disclosure export. The primary dashboard is usable offline after setup and authorized checkpoint restoration.

## Testing methodology

Use pytest for parser, image evidence, calibration execution, API upload validation, registry integrity, abstention and asynchronous export/delete behaviors. A separate benchmark exercises actual checkpoints with a source-calibrated DICOM wrapper around a public frame and a synthetic report.

## Experimental results

The historical classifier progressed from 45.77% to 89.16% and 91.29% across the original, Phase 2 and Phase 3 checkpoints. Phase 3 external accuracy was 86.76% on 589 three-class images. In a paired runtime comparison, CPU and CUDA each achieved 91.29% accuracy, with five predicted-label disagreements across 2,307 images. CUDA matched all frozen reference labels. Phase 4 historical and external accuracies were 90.07% and 81.49%. Full results and benchmark scope appear in the companion manuscript and research notes.

## Comparative analysis

The displayed original-to-Phase-3 endpoints differ by 45.52 percentage points. Source precision gives 45.51 points after rounding. This is a descriptive historical comparison. Changes in backbone, training, preprocessing and selection prevent attribution to a single factor.

## Security and privacy

The workspace defaults to loopback and transient results. The API checks a shared key before case access and verifies model digests. Minimal exports exclude original scans and report text. DICOM can contain burned-in identifiers, so operators must supply de-identified inputs.

## Limitations

No independent six-class patient cohort or adjudicated paired image/report discrepancy cohort was available. Near-OOD recall remains low. External views were restricted and images lacked identifiers for cluster-aware inference. HC intervals are imperfectly calibrated. This study does not establish clinical performance.

## Future scope

Obtain multicentre patient-disjoint cohorts with documented equipment and demographics, agree on plane suitability and expert reference standards, and prospectively evaluate selective risk and clinical workflow.

## Conclusion

RadVerify provides a local workflow for inspecting ultrasound classification and experimental image evidence. Its strict comparison remains conservative when the available evidence cannot support a verified finding.

## References

The editable manuscript contains the shared references and dataset citations.
