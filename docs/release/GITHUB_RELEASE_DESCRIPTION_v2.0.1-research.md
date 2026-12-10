# RadVerify 2.0.1 Research

RadVerify provides a local Windows workspace for fetal ultrasound research. The original RAVEN AI dashboard connects to the authenticated FastAPI service on the same loopback origin. Streamlit remains optional. The primary workflow supports experimental Phase 3 classification, head circumference evidence, strict report comparison, JSON/PDF exports and local history controls.

The frozen classifier achieved 91.29% historical six-class accuracy across 2,307 images and 86.76% on a separate 589-image three-class cohort. Experimental measurements stay separate from verification. The selected runtime has no compatible validated OOD gate. Clinical discrepancy performance remains unknown.

This source-only prerelease excludes local datasets and checkpoints. See docs/release/STARTUP_COMMANDS.md for Windows installation and authorized model restoration. Use de-identified data and keep the service local.

## Verification and performance

- Windows Python 3.12 on CPU or the optional PyTorch CUDA 12.8 profile for compatible NVIDIA hardware. The RTX 4050 CUDA profile was verified separately.
- 54 CPU tests and 54 CUDA tests passed. The offline browser workflow exercised operator authentication, upload, asynchronous analysis, redacted exports and case deletion.
- Phase 3 uses EfficientNetV2-S. Experimental head circumference uses CPU segmentation with two model estimates and an agreement rule. Strict comparisons abstain when evidence eligibility is unmet.
- Warm end-to-end median for the single HC18 benchmark frame was 11.57 s on CPU and 12.07 s with CUDA classification. Segmentation ran on CPU in both profiles.
- Uploads are authenticated and bounded before multipart parsing. The supported service binds to loopback. See the dependency report for scanner entries outside this runtime path.
- Restore separately authorized, digest-verified checkpoints following docs/release/STARTUP_COMMANDS.md. The source can start and disclose unavailable inference without them.
