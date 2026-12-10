# RadVerify model recovery report

## Recovered

The Phase 3 EfficientNetV2-S checkpoint was recovered at `data/phase3/v2s_256/best.pt`.

- SHA-256: `d5759da6d77e664ac2722d741d0947783b6dcea385bb9137e5031e4f83186d0b`
- Registry: exact path and digest match in `config/model_registry.json`
- Framework: PyTorch
- Architecture: EfficientNetV2-S
- Input: 256 × 256 grayscale converted to RGB
- Classes: abdomen, femur, cerebellum, skull, ventricles, four-chamber heart
- Temperature: `0.9064129171538341`
- TTA: three translated views

The legacy Keras checkpoint `models/best_model.keras` was verified as an intact SHA-256 match, but is EfficientNet-B0 and must not be substituted for the Phase 3 checkpoint.

## Recovery methods

- Inspected branches, tags, reflog, stash, local objects and Git LFS storage.
- Fetched the authorized intended remote `https://github.com/AbinRoy396/RadVerify.git`.
- Searched the workspace, a second local copy, and WSL storage for checkpoints and manifests.
- Compared candidate hashes with `config/model_registry.json` and frozen results.
- Local LFS object verification passed; the recovered PyTorch checkpoint is a normal local file.

## Remaining

Most archived Keras paths remain pointers or unavailable objects. Their redistribution requires separate authorization. No arbitrary pretrained checkpoint was represented as a recovered RadVerify checkpoint.
