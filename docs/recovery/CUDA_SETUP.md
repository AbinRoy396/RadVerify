# CUDA setup audit

## Existing working environment

`.venv_ml` uses PyTorch `2.11.0+cu128`, torchvision `0.26.0+cu128`, and detects RTX 4050.

Verified:

- `torch.cuda.is_available()` = true
- GPU = NVIDIA GeForce RTX 4050 Laptop GPU
- GPU tensor allocation succeeded on `cuda:0`
- Recovered Phase 3 checkpoint loaded and inferred on GPU
- Peak PyTorch allocation for a one-image 256-pixel batch was 474.23 MiB

The CPU release environment remains available and preserved:

- `torch 2.11.0+cpu`
- `torchvision 0.26.0+cpu`

## Benchmark

- CPU release median one-image batch: 169.59 ms
- cu128 GPU warm median: 43.66 ms
- Cold GPU observation: 503.40 ms
- CPU `.venv_ml` cold observation: 278.43 ms

These are synthetic batch benchmarks, not clinical throughput evidence.
