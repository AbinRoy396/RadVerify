# RadVerify storage audit

## Measured footprint

- `data/`: 31.73 GiB
- `data/phase2/`: 17.26 GiB
- `data/phase3/`: 1.81 GiB
- `models/`: 51.09 MiB
- `.venv_ml/`: 4.32 GiB
- `.venv_release/`: 2.97 GiB
- `.git/`: 88.65 MiB

## Preserve

- datasets and manifests
- model checkpoints and archives
- training logs and frozen metrics
- raw predictions and evaluation NPZ files
- Git objects and LFS storage
- release PDFs, slides and screenshots

## Safe cleanup after approval

- Python `__pycache__` and `.pytest_cache`
- duplicate package/download caches
- temporary browser downloads
- generated thumbnails and `uploaded_media_*` files

Do not run Git garbage collection or prune LFS objects while recovery and redistribution remain open.
