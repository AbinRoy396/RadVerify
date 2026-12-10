# RadVerify 2.0 final recovery and release status

## Status

The Phase 3 checkpoint is recovered, hash-verified and reproduces the frozen accuracy band. Public publication remains no-go until redistribution and self-contained artifact decisions are finalized.

## Verified

- 49 tests pass in the release environment.
- Phase 3 checkpoint SHA-256 matches the registry.
- Historical accuracy is reproduced at 91.24%.
- External three-class accuracy is 86.76%.
- RTX 4050 CUDA tensor allocation and checkpoint inference are verified.
- Browser workflow, exports and deletion pass.
- Uniform invalid-image validation now precedes model loading.

## Remaining blockers

- Public redistribution rights and an artifact acquisition mechanism.
- Public source-only behavior for missing checkpoints.
- Compatible integrated OOD gate remains unavailable.
- Clinical discrepancy accuracy remains unknown.
- Legacy external asset dependencies in the frontend.

Experimental classifications and measurements remain research-only. Missing calibration or anatomical evidence remains unverifiable.
