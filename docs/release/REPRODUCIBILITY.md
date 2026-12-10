# Reproduction and experimental audit

## Evidence map

| Endpoint | Local artifact | Interpretation |
|---|---|---|
| Six-class original and Phase 2 | data/phase2/core_original_test.json and core_candidate_test.json | Historical comparison with unknown original training membership |
| Phase 3 selection and results | data/phase3/selection.json, classification_development.json and frozen_classification_results.json | Development selection, historical benchmark and limited external three-class result |
| Phase 3 OOD | data/phase3/ood_frozen.json, ood_manifest.json and ood_evaluation.json | Threshold and cohort specific |
| Phase 4 hierarchy | data/phase4/hierarchy_frozen.json, hierarchy_results.json and hierarchy_comparison.json | Includes per-class reports, near rejection and patient bootstrap where available |
| HC18 | data/phase2/hc18_results.json, data/phase3/hc_geometry_historical.json and data/phase4/hc_uncertainty_results.json | Source-calibrated geometry and selected historical MAE |
| FL, BPD, AC and cardiac | data/phase4/fl_domain_audit.json, data/phase3/bpd_development.json, acouslic_results.json and cardiac_experiment.json | Separate cohorts with no verification eligibility |
| Application | data/release/tests.xml, benchmark_cpu.json and benchmark_cuda.json | Software behavior and one-frame performance |
| Artifact integrity | config/model_registry.json | Trusted paths and SHA-256 values |

Run commands from the project root after following DEPLOYMENT.md. See docs/PHASE3_RESEARCH.md and docs/PHASE4_RESEARCH.md for the exact experiment lineage and shell commands. The experiment entry points expose argument help without training.

```powershell
.\.venv_release\Scripts\python.exe -m scripts.train_phase2 --help
.\.venv_release\Scripts\python.exe -m scripts.score_phase3_frozen --help
.\.venv_release\Scripts\python.exe -m scripts.train_phase4_hierarchy --help
.\.venv_release\Scripts\python.exe -m scripts.score_phase4_hierarchy --help
.\.venv_release\Scripts\python.exe -m scripts.summarize_phase4 --help
python -m scripts.build_release_materials
```

Environment variables, split parameters, random seeds and model selection should be read from the original scripts, manifests, frozen JSON and captured logs for each run. Do not generate a new split to recreate a frozen test. Use the original manifest and recorded checkpoint hash. Data/log paths listed here refer to this local workspace and can be restored from the original study archive. Dataset pixels and checkpoint binaries are not included in the source commits. The local benchmark uses the RTX 4050 for PyTorch classification; the TensorFlow segmenters are CPU-only in both profiles.

## Dataset cards

| Source | Scope | Acquisition and eligibility |
|---|---|---|
| Fetal Planes DB | Standard maternal-fetal planes with patient IDs in metadata | https://doi.org/10.5281/zenodo.3904280 · Use source-provided patient grouping and exact label mapping. |
| FOCUS | Ultrasound annotations and labels for mapped supplemental tasks | https://doi.org/10.5281/zenodo.14597550 · Inspect source terms and label mapping before redistribution. |
| Romanian fetal brain planes | External images in three mapped classes, 589 analyzed | https://doi.org/10.5281/zenodo.14093338 · The evaluated manifest lacks patient IDs. |
| HC18 | 2D head ultrasound contours and pixel calibration | https://doi.org/10.1371/journal.pone.0200412 · Use documented annotations and scale. |
| ACOUSLIC | Abdominal circumference segmentation and measurement | https://doi.org/10.5281/zenodo.12697994 · Separate cohort and measurement method. |
| UCL femur annotations | External FL audit with source landmarks | https://doi.org/10.5522/04/30819911 · Use only eligible frames with valid landmarks and scale. |
| African ultrasound review | Potential external development source | https://doi.org/10.5281/zenodo.7540448 · Dataset identification does not establish evaluation eligibility. |

Class distribution, exclusion reasons, split labels and source identifiers are recorded in the manifests rather than inferred from scores. Exclude rows with unsupported mappings and invalid geometric scale from the corresponding task. Where patient IDs are absent, do not infer patient independence. Review upstream terms at acquisition. Do not redistribute scans or weights without checking applicable rights and dataset restrictions.

## Model cards

- Legacy EfficientNet-B0 is available for rollback and the historical comparison. Its training membership is unknown.
- Phase 3 EfficientNetV2-S at 256 pixels is the preferred research classifier. Translation TTA and a frozen temperature are registered. Confidence and Grad-CAM are exploratory. An integrated OOD gate is unavailable for this model.
- Phase 4 encoder and hierarchical head remain a paired experimental alternative. Their near rejection gain came with lower historical and external accuracy. The registry describes the pairing.
- HC18 U-Net and Attention U-Net run only in the experimental branch. Explicit suitability review, valid physical geometry and a disagreement gate precede any estimate. Research output cannot support verification.
- FL, BPD and AC experiments are audit artifacts. Their models lack demonstrated eligibility for strict comparisons.

## Statistical interpretation

The Phase 4 historical 95% patient bootstrap interval was 88.88–91.25% over 573 clusters. Near rejection was 40.48% with descriptive interval 26.19–54.76%. The external three-class cohort lacks patient IDs, which prevents cluster-aware uncertainty there. McNemar significance is withheld because independent paired patient-level binary outcomes for the original-versus-selected comparison were not established. The saved confusion, calibration, OOD and HC plots show the observed operating characteristics. No post-hoc comparison is described as confirmatory. ECE depends on binning and cohort. A low selective MAE applies to retained cases only.

## Ablation inventory

| Question | Evidence and boundary |
|---|---|
| Architecture and resolution | Development variants in classification_development.json. Use matched rows for within-protocol observations. Overall phase comparisons change multiple factors. |
| Preprocessing and augmentation | Scripted in training pipelines. Independent causal effects have not been isolated. |
| Temperature calibration | Fixed-logit evaluation preserves argmax and measures ECE. |
| OOD and hierarchy | Saved detector comparisons and near/far operating points. The deployed research classifier lacks an integrated compatible OOD gate. |
| Contrastive variant | Development evidence only, recorded with the hierarchy experiments. |
| HC disagreement | Frozen-gate replay quantifies error and coverage conditional on passing selection. |
| Evidence-aware verification | Controlled software cases verify enforcement of missing or unsupported evidence. Paired clinical outcomes are unavailable. |

## Independent evidence search

- FADA provides expert interpretations over previously released datasets. Provenance overlap must be checked, and these descriptions do not supply adjudicated discrepancies between paired reports and scans. https://zenodo.org/records/20381238
- The 2026 multicentre landmark benchmark is a candidate for selective HC, BPD, AC and FL validation. Its released tasks cover biometry planes rather than the exact six-class label taxonomy. Audit overlap with the Fetal Planes and HC18 sources before designating an independent subset. https://doi.org/10.1038/s41598-026-47854-3
- iFIND researchers describe a six-view classification study. The evaluated images were unavailable for this release, and view coverage and permission would require confirmation. https://pmc.ncbi.nlm.nih.gov/articles/PMC11724865/
- The Romanian historical external test remains a three-class analysis. The original Fetal Planes-derived public mirrors are not new independent sources.

No published source identified here establishes an available six-class patient-disjoint benchmark or an adjudicated discrepancy evaluation for the locked RadVerify pipeline.

## Build the academic artifacts

Install the authoring dependencies in a separate Python 3.12 environment. They are not necessary for the application.

```powershell
python -m pip install python-docx==1.2.0 python-pptx==1.0.2 matplotlib==3.9.0 reportlab==5.1.3
python -m scripts.build_release_diagrams
python -m scripts.build_release_materials
```

The figure build expects the local historical plots and data/release/final_cpu.json and final_cuda.json. Use scripts/smoke_original_frontend.py to regenerate genuine application screenshots before rebuilding the defense deck. See CPU_CUDA_CONSISTENCY_REPORT.md for the frozen evaluation procedure.
