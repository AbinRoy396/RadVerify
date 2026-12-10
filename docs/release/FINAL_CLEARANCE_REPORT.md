# RadVerify 2.0.1 final clearance report

This report records the earlier development-branch clearance. See the [main integration record](MAIN_INTEGRATION.md) for conflict resolutions and the final release path.

RadVerify is ready for a **local academic demonstration** with authorized checkpoints. Its RAVEN AI dashboard and FastAPI service share a loopback origin. Streamlit is optional. The source-only development branch is the publication target. Main integration and the tagged prerelease are blocked by conflicting histories. Clinical deployment remains out of scope.

The frozen Phase 3 EfficientNetV2-S classifier reproduced **91.29% historical six-class accuracy** on 2,307 images using the isolated RTX 4050 environment with the updated decoder. All 2,307 predicted labels matched the frozen reference. Balanced accuracy was 92.29% and macro F1 was 0.9197. The separate historical external three-class result was 86.76%. Original training membership could not be established. Neither result measures clinical discrepancy detection. No new training took place.

The Phase 3 SHA-256 remains `d5759da6d77e664ac2722d741d0947783b6dcea385bb9137e5031e4f83186d0b`. The local backup preserves all six checkpoints, frozen evaluations, academic materials, the existing 2.0.0 tag, and a verified Git bundle. No Git LFS pointer is shipped in this development tree. Existing unrelated public refs still reference legacy weights and environments. Their LFS availability was outside the source-only publication check.

## Evidence and status

| Task | Status | Evidence |
|---|---|---|
| 1. Workspace and backup | PASS | SHA-256 copy manifest and Git bundle verified. Original research files and environments preserved. |
| 2. Security audit | PASS for the supported loopback profile | Authenticated bounded uploads, local CORS, redacted logging and source/history screening. See dependency report for remaining scanner entries. |
| 3. Licensing | PARTIAL | Source and local-font notices verified. Trained-weight redistribution remains unresolved and is excluded. |
| 4. Restoration | PASS | Restoration and artifact digest verified in isolated directories. Bad digests, Git LFS pointers and conflicting destination files rejected. |
| 5. Independent CUDA | PASS | Windows Python 3.12, standalone cu128 environment and RTX 4050 inference verified. |
| 6. Application quality | PASS | RAVEN desktop and mobile with authentication, upload, queued analysis, redacted PDF and JSON, history deletion and visible missing OOD gate. |
| 7. Testing and performance | PASS | See the regression and benchmark measurements below. |
| 8. Academic documentation | PARTIAL | PDF and PowerPoint visual review complete. Word structure checked. Native Word render remains unverified. |
| 9. Manuscript | PARTIAL | Scientific scope, citations and candidate venues reviewed. Author, institutional and submission approvals remain open. |
| 10. Repository preparation | PASS | Source, local fonts, authentic empty-dashboard screenshot, restoration tools, tests and research documentation staged by allowlist. |
| 11. Staging and commit | PASS on the release commit | Clean staged diff and positive allowlist, with final secret and sensitive-file screening. |
| 12. Publication and main integration | PARTIAL | The development branch is the cleared publication target. An isolated main merge preview found 31 conflicts requiring manual reconciliation. |
| 13. Tagged prerelease | BLOCKED | Verified main integration is a prerequisite for tagging and publishing. |
| 14. Verify published repository | PARTIAL | See the publication receipt for the actual remote development commit and independent checkout. The new tag and prerelease are blocked. |
| 15. Startup verification | PASS | Primary dashboard/API on CPU and CUDA, plus optional Streamlit, checked on Windows. |
| 16. Final documentation | PASS | The reports linked below cover the supported release scope and open gates. |

The browser exercised local authentication, uploads, evidence review, export and deletion with outbound browser requests blocked. The backend offline harness observes Python socket activity. The source-only environment disclosed unavailable weights. Without a compatible validated OOD gate, affected verification paths returned `unverifiable`. Experimental classification and HC evidence cannot supply a definitive strict verification result.

## Publication boundary

The repository includes the application, tests, setup and restoration scripts, model metadata, scientific and operator documentation, local fonts with notices, and the real pre-upload dashboard screenshot. Local weights, datasets, source images, case databases, logs, clinical information, environments, supplements and raw predictions are excluded. See the [candidate branch](https://github.com/AbinRoy396/RadVerify/tree/radverify-2.0) and [GitHub publication report](GITHUB_PUBLICATION_REPORT.md). Verify any public commit ID against the remote branch. No v2.0.1 tag or GitHub prerelease URL exists for this candidate.

- [Startup and reproduction commands](STARTUP_COMMANDS.md) · [Clean CUDA installation](CLEAN_CUDA_INSTALLATION_REPORT.md) · [Benchmark](FINAL_BENCHMARK_REPORT.md)
- [Security](SECURITY_AUDIT.md) · [Dependency findings](DEPENDENCY_SECURITY_REPORT.md) · [Offline verification](OFFLINE_VERIFICATION_REPORT.md)
- [Licensing](LICENSE_AND_PROVENANCE_AUDIT.md) · [Restoration](MODEL_RESTORATION_REPORT.md) · [Backup](BACKUP_AND_RECOVERY_GUIDE.md)
- [Academic documents](ACADEMIC_DOCUMENT_REVIEW.md) · [Manuscript readiness](PUBLICATION_READINESS.md) · [Demonstration](DEMO_PORTFOLIO.md)
- [Readiness checklist](FINAL_RELEASE_READINESS.md) · [Draft release description](GITHUB_RELEASE_DESCRIPTION_v2.0.1-research.md)

The final patched-stack regression results were **54 passed on CPU in 83.54 s** and **54 passed on RTX 4050 CUDA in 64.06 s**. These runs include the two new upload transport and CORS regression cases. The staged Markdown relative-link check found zero missing targets. The broken Grad-CAM manuscript link was replaced with the original CVF paper.

The release-stack warm median for a single benchmark frame was 11.57 s on CPU and 12.07 s with RTX 4050 classification. The eight benchmark runs all preserved strict HC abstention. The benchmark report records the measured initial runs, warm percentiles and hardware scope.
