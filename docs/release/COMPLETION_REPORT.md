# RadVerify 2.0 completion report

This historical 2.0 report is retained. See [2.0.1 final stabilization](FINAL_STABILIZATION_REPORT.md) for the original dashboard integration, final consistency comparison and 2.0.1 decisions.

## Phase status

| Phase | Status | Evidence and remaining work |
|---|---|---|
| 5 · Local application integration | Core research workflows completed | The browser can submit a public frame, poll for native inference, inspect evidence, download PDF and JSON, and delete the session. The preferred classifier has no compatible validated OOD gate. Landmark display and independent automated plane suitability remain unavailable. Minimal-disclosure exports represent supported structured measurements. The integrated medical evidence stays research-only. |
| 6 · Engineering and academic release | Local research candidate | Windows dependency installation, regression, browser workflow, CPU/CUDA benchmarking, deployment guide, defense materials and editable diagrams were produced. Independent validation is blocked. Performance data are one-frame observations, without production load or mobile/screen-reader characterization. |
| 7 · Scientific and publication package | Draft package completed · validation and submission pending | The evidence audit, manuscript, figures, literature comparison, venue shortlist, declarations and portfolio materials are local. Independent cohorts, authorship and institutional declarations remain unresolved. The manuscript needs venue-specific review and formatting. |

## Evidence-backed results

| Endpoint | Result |
|---|---|
| Historical six-class benchmark, 2,307 images | Original 45.77%, Phase 2 89.16%, Phase 3 EfficientNetV2-S 91.29%, and Phase 4 hierarchy 90.07%. Phase 3 macro F1 0.920 and ECE 0.0254. Original checkpoint training membership is unknown. |
| Previously evaluated external brain cohort, 589 images | Phase 3 86.76%, Phase 4 81.49%. Three classes and patient IDs unavailable in the evaluated manifest. |
| Near-OOD, 42 unsupported brain examples | Phase 3 combined detector 11/42, Phase 4 hierarchy 17/42. Phase 4 descriptive interval 26.19–54.76%. |
| Far-OOD and known acceptance | Phase 4 rejected 450/450 far proxies and accepted 94.10% of known cases. Phase 3 combined detector AUROC 0.9853 and AUPR 0.9798 across 792 OOD images and 2,307 knowns. |
| HC18 segmentation | Phase 2 Dice 0.948 and IoU 0.911. |
| Selective head circumference | Phase 4 retained 140/160 at 2.916 mm MAE and 85.00% interval coverage. Ungated dual prediction had 4.526 mm MAE across 159 geometrically measurable images. |
| Other biometric research | External FL 11.04 mm MAE and 9.23 mm after retaining 95/106. BPD development MAE 19.49 mm. AC test MAE 39.68 mm and Dice 0.625. These models remain outside strict verification. |
| Integrated software behavior | The public HC18 frame yielded an experimental HC estimate and an unverifiable strict HC result. The accompanying report text was synthetic. |

The historical improvement is 45.52 percentage points when subtracting the displayed endpoints and 45.51 points when calculated before rounding. The comparison is descriptive. The historical split has been reused.

## Verification and repository milestones

The clean Windows CPU environment passed 47 tests, with zero failures and zero skips. This includes the 39 preserved tests, the native analysis integration, checkpoint integrity, limited exports, deletion, consent and concurrent synthetic report perturbations. pip check reported no broken requirements. CUDA inference was verified using the existing compatible RTX 4050 environment. A fresh CUDA installation was not performed. Browser screenshots document a public HC18 upload, local analysis, download and deletion. The academic PDFs and PowerPoint rendering were visually checked. Editable Word containers were opened with python-docx for structural inspection. Native Word PDF conversion did not complete on this workstation.

- 1e51f01 ? Source-only baseline of existing phases.
- 7fc676f ? Local inference, application and privacy integration.
- 34c1bd8 ? Verified Windows research deployment and regression milestone.

## Integrated CPU and GPU benchmark

The pipeline executed four repeats per profile using an HC18 validation frame wrapped in DICOM with source-provided spacing. The RTX 4050 ran only the PyTorch classifier. Segmentation used TensorFlow on CPU. Startup is pipeline initialization. End-to-end latency excludes PDF generation and transport. Model access figures include checksum and loading on first use. GPU memory reports PyTorch allocation rather than total GPU memory.

| Metric | CPU | RTX 4050 classifier |
|---|---:|---:|
| Pipeline startup | 10.65 s | 13.82 s |
| Cold pipeline | 16.65 s | 20.33 s |
| Warm pipeline median | 12.84 s | 12.13 s |
| Warm pipeline p95 (n=3) | 13.92 s | 12.20 s |
| Cold classifier checkpoint access | 618 ms | 665 ms |
| Cold segmenter checkpoint access (both models) | 490 ms | 577 ms |
| Warm classifier median, with Grad-CAM | 280 ms | 199 ms |
| Warm segmentation median | 10.80 s | 10.19 s |
| Warm parsing median | 0.38 ms | 0.39 ms |
| Warm PDF median | 5.89 ms | 5.91 ms |
| Peak process working set | 1,477 MiB | 1,973 MiB |
| Peak PyTorch CUDA allocation | Not applicable | 291 MiB |

Integrated OOD processing is unavailable. Avoid extrapolating the timing to different scans, equipment or throughput. Earlier timing runs are preserved in data/release/benchmark_cpu.json and benchmark_cuda.json. The final scoped results are data/release/final_cpu.json and final_cuda.json.

## Deliverables and paths

| Deliverable | Status | Path |
|---|---|---|
| Application | Verified local research core | research_workspace.py, research_dashboard.py, api_server.py, pipeline.py |
| Model provenance | Verified local checkpoint registry | config/model_registry.json |
| Tests and browser demonstration | Verified locally | tests/, data/release/clean-tests.xml, data/release/final-browser-smoke.log |
| Setup and security | Local Windows | docs/release/DEPLOYMENT.md, requirements-release.txt, scripts/setup_research.ps1, scripts/start_research.ps1, scripts/test_research.ps1, .env.example, SECURITY.md |
| Demo input and report | Authorized public demonstration input and local export | data/release/public_hc18_demo.dcm, data/release/final_cuda.pdf |
| Technical report | Editable Word and PDF | output/radverify-release/technical_report.docx and technical_report.pdf |
| Defense slides | 19 editable slides with notes | output/radverify-release/radverify-defense.pptx |
| Viva | Editable Word and PDF | output/radverify-release/viva.docx and viva.pdf |
| Technical diagrams | Editable Mermaid, PNG and SVG | docs/release/diagrams/, output/radverify-release/figures/ |
| Scientific manuscript | IEEE-style sectioned draft, editable Word and PDF | output/radverify-release/manuscript.docx and manuscript.pdf |
| Research evaluation and model cards | Repository experiment archive and evidence map | docs/release/REPRODUCIBILITY.md, docs/PHASE3_RESEARCH.md, docs/PHASE4_RESEARCH.md |
| Publication packet | Draft and author inputs pending | docs/release/PUBLICATION.md |
| Figures, screenshots, portfolio and demo scripts | Local materials | docs/release/FIGURES.md, docs/release/DEMO_PORTFOLIO.md, output/radverify-release/ |
| Independent classification and clinical discrepancy cohorts | Blocked | docs/release/REPRODUCIBILITY.md |

## Security and known limits

The service uses an environment key, loopback binding, bounded application upload checks, checkpoint verification, opt-in case retention and opt-in external explanation. The security audit found an earlier development key default in Git history and retired it from runtime entry points. Rewriting history would require separate authorization. Files outside managed retention paths require local review. SQLite and local outputs rely on OS controls. The application has no multi-tenant authorization, independently audited deletion guarantees, clinical governance or regulatory determination. Do not interpret model attention, candidate measurements or software test success as clinical accuracy.

## Reproduce locally

Run these from the repository root in separate terminals where indicated. Use the same environment key for the API and workspace. Add the setup switch -Cuda for a supported NVIDIA environment.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup_research.ps1
$env:RADVERIFY_API_KEY = [guid]::NewGuid().ToString()
powershell -ExecutionPolicy Bypass -File scripts/start_research.ps1 -Service API
# In a second terminal, set RADVERIFY_API_KEY to the same value.
powershell -ExecutionPolicy Bypass -File scripts/start_research.ps1 -Service Workspace
powershell -ExecutionPolicy Bypass -File scripts/test_research.ps1
```

## Completion checklist

- [x] Preserve Phase 1?4 sources and existing experiment artifacts.
- [x] Verify model identity, evidence gating, application exports and local deletion.
- [x] Install and test a clean Windows CPU environment and benchmark the RTX 4050 profile.
- [x] Generate editable academic artifacts, research review materials and portfolio copy.
- [ ] Obtain independent patient-separated evaluation and adjudicated discrepancies.
- [ ] Resolve author declarations and select a venue before any submission.

## Remaining evidence gates

- Secure an authorized patient-disjoint external cohort matching all six views. Freeze the joint classifier and rejection configuration before evaluation.
- Obtain paired scans and reports with independent adjudication and a prespecified analysis of finding-level performance, coverage and confidence intervals.
- Validate per-scan anatomical suitability and calibrated physical geometry on eligible multicentre cohorts before reconsidering automated biometry inputs.
- The existing source license is MIT. Confirm dataset and weight terms separately before distributing artifacts.
- Confirm authorship, funding, ethics and publication rights before a venue-specific submission.
