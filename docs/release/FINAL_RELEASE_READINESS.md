# Release readiness decisions

This report records the earlier development-branch clearance. See the [main integration record](MAIN_INTEGRATION.md) for conflict resolutions and the final release path.

| Decision | Status |
|---|---|
| Local academic demonstration | GO with authorized local checkpoints, a de-identified research image and a synthetic report. |
| GitHub source-only development branch | GO after the security, privacy and regression gates in the final clearance report. |
| Merge to GitHub main and publish the tagged prerelease | BLOCKED by 31 conflicts between unrelated histories. |
| Public release with trained checkpoints | NO-GO. Redistribution rights for all six artifacts remain unverified. |
| Research paper submission | HOLD for author approvals, institutional and data-use declarations, and venue-specific preparation. |
| Clinical deployment | NO-GO. Independent clinical discrepancy validation and applicable regulatory clearance are outstanding. |

- [x] Confirmed original dashboard, CPU and CUDA runtimes, and source-only safety behavior.
- [x] Preserved model digests, frozen evaluation evidence, Git history and the existing local tag.
- [x] Reviewed upload security, dependencies, staged content and third-party provenance.
- [x] Prepared local documentation, authentic screenshots, and the GitHub release description.
- [ ] Reconcile and verify GitHub main before creating or publishing the new tag.
- [ ] Obtain checkpoint redistribution rights before including trained weights.

See the [final clearance report](FINAL_CLEARANCE_REPORT.md) and [GitHub publication report](GITHUB_PUBLICATION_REPORT.md).
