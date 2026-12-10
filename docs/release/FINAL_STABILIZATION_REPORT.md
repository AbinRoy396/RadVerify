# Final stabilization report

RadVerify 2.0.1 integrates the original RAVEN AI dashboard with the root FastAPI service. The working branch is radverify-2.0. The audited base is 368ff49 and the existing v2.0.0-research tag is preserved. This cycle used frozen checkpoints and added no training. GitHub activity was limited to reading the original frontend at 1c6f1e6f4c2aeb25778131f29fa088f73d811090 and inspecting refs. Publication actions remain unexecuted.

## Results

| Check | Result |
|---|---|
| Primary desktop and mobile browsers | Passed on Edge with the actual CUDA backend. Authenticated model readiness, public DICOM upload, text report upload, polling, classification, experimental HC, evidence states, JSON/PDF export, history and deletion passed. |
| Browser network and application errors | Zero external application requests and zero browser console errors. One expected HTTP 415 for a deliberately invalid image. All 37 other captured responses were HTTP 200. |
| Strict evidence | All four measurements in the synthetic demonstration remained unverifiable. Experimental HC remained a separate estimate. The Phase 3 OOD result was unavailable. |
| Historical evaluation | Both CPU and CUDA scored 91.287386% on 2,307 images. The devices disagreed on five labels. CUDA matched all frozen reference labels. |
| External evaluation | Preserved the previously evaluated 86.76% external three-class classification result. |
| Checkpoint restoration | All six registered files matched SHA-256. Phase 3 was restored to an isolated test destination. Automated fixtures confirmed pointer and checksum rejection and non-overwriting behavior. An isolated missing-HC checkpoint injection kept classification available, made experimental HC unavailable, and preserved strict HC abstention. |
| Regression tests | CPU 52/52 in 64.17 s and CUDA 52/52 in 64.95 s. Zero failures, errors or skips. The original 50 tests were preserved. |
| Startup wrappers | CPU API on 8763, CUDA frontend on 8764 and optional Streamlit on 8765 all reached localhost health. The two API profiles reported the intended device and verified checkpoint. |
| Environment | CPU and CUDA profiles passed pip check. The current CUDA profile shares .venv_ml dependencies. A prior separate clean CUDA profile remains available. |

## Files and evidence

- [Frontend integration](FRONTEND_INTEGRATION_REPORT.md) and [offline verification](OFFLINE_VERIFICATION_REPORT.md) document the browser and same-origin architecture.
- [Paired evaluation](CPU_CUDA_CONSISTENCY_REPORT.md) and [benchmarks](FINAL_BENCHMARK_REPORT.md) separate cohort classification timing from pipeline timing.
- [Restoration](MODEL_RESTORATION_REPORT.md), [model cards](MODEL_CARDS.md), and [distribution audit](MODEL_DISTRIBUTION_AUDIT.md) specify verified local artifacts and public boundaries.
- [Startup commands](STARTUP_COMMANDS.md), [demonstration](DEMO_PORTFOLIO.md), [abstract](PROJECT_ABSTRACT.md), and [system architecture](SYSTEM_ARCHITECTURE.md) cover operation.
- [Release readiness](FINAL_RELEASE_READINESS.md) contains the staging allowlist and publication commands. [Draft release notes](GITHUB_RELEASE_DESCRIPTION_v2.0.1-research.md) describe the proposed source-only scope.

The modified source includes api_server.py, the original frontend files, the model manifest, restoration and evaluation tools, Windows setup/start scripts and regression tests. Existing recovery changes remain in the worktree. Neither the duplicate untracked modules/api_server.py nor local assets enter the proposed staging list.

Genuine before, after, analysis, evidence and mobile screenshots, browser request evidence, backend log, JSON and PDF examples are under output/radverify-release/frontend-2.0.1. Refreshed editable report and manuscript, PDF siblings, defense PPTX, viva PDF and architecture images are under output/radverify-release/academic-2.0.1. These local deliverables remain excluded from the suggested Git staging list. The PDF siblings and the PowerPoint PDF render were visually reviewed. DOCX files passed structural checks. Native Word rendering was outside the verified results. Any public redistribution of figures, weights or screenshot content requires review.

Keep the academic workflow local, with authorized weights and de-identified inputs. The remaining public and clinical gates are listed in [release readiness](FINAL_RELEASE_READINESS.md).
