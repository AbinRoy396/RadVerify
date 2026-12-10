"""Check CUDA and run one mixed-precision optimizer step on a small feature model."""
import json
from time import perf_counter

import torch
from torch import nn


def benchmark():
    if not torch.cuda.is_available():
        raise RuntimeError("PyTorch cannot access CUDA")
    torch.cuda.reset_peak_memory_stats()
    left = torch.randn(2048, 2048, dtype=torch.float16, device="cuda")
    right = torch.randn_like(left)
    for _ in range(4):
        _ = left @ right
    torch.cuda.synchronize()
    start = perf_counter()
    for _ in range(20):
        _ = left @ right
    torch.cuda.synchronize()
    elapsed = perf_counter() - start
    classifier = nn.Sequential(
        nn.Conv2d(3, 16, kernel_size=3, stride=2), nn.ReLU(), nn.AdaptiveAvgPool2d(1),
        nn.Flatten(), nn.Linear(16, 6),
    ).cuda()
    inputs = torch.randn(8, 3, 224, 224, device="cuda")
    targets = torch.arange(8, device="cuda") % 6
    optimizer = torch.optim.AdamW(classifier.parameters(), lr=0.001)
    scaler = torch.amp.GradScaler("cuda")
    before = classifier[-1].weight.detach().clone()
    with torch.autocast("cuda", dtype=torch.float16):
        loss = nn.functional.cross_entropy(classifier(inputs), targets)
    scaler.scale(loss).backward()
    scaler.step(optimizer)
    scaler.update()
    if not torch.isfinite(loss) or torch.equal(before, classifier[-1].weight):
        raise RuntimeError("Mixed-precision optimizer smoke test failed")
    return {"torch": torch.__version__, "cuda_runtime": torch.version.cuda,
            "gpu": torch.cuda.get_device_name(), "float16_matmul_mean_ms": elapsed * 50,
            "single_batch_loss": float(loss.detach()),
            "peak_allocated_mib": torch.cuda.max_memory_allocated() / 2**20}


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
