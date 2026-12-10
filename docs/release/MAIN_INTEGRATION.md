# RadVerify 2.0.1 integration record

The isolated merge started at main `1c6f1e6f4c2aeb25778131f29fa088f73d811090` and merged the verified development commit `d7403384000bcb5c6db4ab72b3e0e80883bcd456`. The actual merge surfaced **34 add/add conflicts**. Both commits remain in the merge ancestry. The existing MIT license is byte-identical on both branches, and the original commits preserve attribution.

| Conflict | Resolution and reason |
|---|---|
| .dockerignore | Retained the verified exclusions for local environments, case databases, DICOM files and outputs. |
| .github/workflows/backend-ci.yml | Retained the source-only Windows job and independent authenticated test setup. |
| .gitignore | Retained local secret, environment, checkpoint and output exclusions. |
| README.md | Retained the RAVEN screenshot, current setup and restoration links, research disclosure, and scoped statistics. |
| api_server.py | Retained early upload authentication, size and media checks, loopback CORS, runtime diagnostics, and authenticated exports and deletion. |
| docker-compose.yml | Retained loopback host bindings and required environment-provided operator key. Windows launch scripts are the audited path. |
| frontend/README_STREAMLIT.md | Retained the optional workspace guidance and authenticated setup. |
| frontend/app.js | Retained environment-aware API header handling in the older frontend entry point. |
| frontend/index.html | Retained the same-origin dashboard, operator dialog and local asset paths. |
| frontend/script.js | Retained live analysis and explicit evidence status. The older simulated workflow stays in history. |
| frontend/streamlit_app.py | Retained the optional authenticated API connection and current result handling. |
| frontend/styles.css | Retained the original layout with bundled fonts, responsive behavior and local symbol fallbacks. |
| modules/ai_analyzer.py | Retained the measured evidence path and conservative calibration requirements. |
| modules/comparison_report.py | Retained the evidence-aware report result mapping. |
| modules/database.py | Retained the current opt-in retention and case deletion behavior. |
| modules/input_handler.py | Retained stricter DICOM validation and calibrated-region handling. |
| modules/nlp_parser.py | Retained the scoped parser and conditional optional NLP support. |
| modules/report_generator.py | Retained evidence-grounded report fields and safe missing-data handling. |
| modules/report_synthesizer.py | Retained the cloud explanation opt-in and restricted payload. |
| modules/result_generator.py | Retained the current result assembly and evidence field mapping. |
| modules/verification_engine.py | Retained explicit eligibility checks and abstention. |
| pipeline.py | Retained Phase 3 research inference and its separation from strict verification. |
| radverify/pipeline.py | Retained the maintained compatibility path and input handling. |
| scripts/evaluate_model_quality.py | Retained the reviewed development evaluator and its guarded output handling. |
| scripts/find_suspect_labels.py | Retained the reviewed development audit script and its guarded output handling. |
| scripts/mine_hard_examples.py | Retained the reviewed development audit script and its guarded output handling. |
| scripts/monitor_backend.ps1 | Retained environment-based authentication. |
| scripts/run_backend.ps1 | Retained a loopback default and environment-based authentication. |
| scripts/start_backend_wsl.sh | Retained the explicit key requirement and loopback binding. Windows launch remains the supported release procedure. |
| streamlit_app.py | Retained the optional authenticated workspace integration. |
| tests/test_ai_analyzer.py | Retained current evidence eligibility and unmeasurable-case expectations. |
| tests/test_input_handler.py | Retained full-frame physical calibration tests. |
| tests/test_verification_engine.py | Retained coverage for missing evidence and false discrepancies. |
| train_model.py | Retained the reviewed development source and documentation for historical reproducibility. No training was run. |

## Compatible material and tree exclusions

The merge restores main's standalone `scripts/clean_dataset_conflicts.py`, which hashes exact duplicates, prefers the holdout when a duplicate spans splits, and copies one selected representative into a separate dataset. This is an offline historical research utility. Its exact-file check is distinct from patient-level separation. It is outside application imports and installation.

Main's historical labeling notes prioritized the same six core views before additional anatomical categories. The expanded taxonomy and earlier sample-count suggestions describe an archived labeling plan. The current taxonomy and benchmark scope are recorded in the [model cards](MODEL_CARDS.md). Dataset reference metadata and creator attribution are available through the canonical records in [reproducibility](REPRODUCIBILITY.md).

The release tree excludes main-only checkpoint pointers and model experiment outputs, the embedded WSL environment, data and image fixtures, logs, a generated export, stale operator guides, and smoke scripts tied to the retired demo key. The old generic utility package has no caller in the verified application. The prior commits retain these paths. In particular, preserving main history retains access to artifacts that were already public through older revisions. The source archive for the new release uses the cleaned tree.

The runtime, frontend, dependencies, model registry, verification logic and evaluation source are byte-identical to the verified development commit. The historical 2,307-image result remains applicable to that implementation. The integration does no training or tuning.

See the [startup guide](STARTUP_COMMANDS.md), [dependency findings](DEPENDENCY_SECURITY_REPORT.md), [research limits](FINAL_CLEARANCE_REPORT.md) and [release description](GITHUB_RELEASE_DESCRIPTION_v2.0.1-research.md).
