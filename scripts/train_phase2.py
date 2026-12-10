"""Run one resumable GPU classification experiment on the audited Phase 2 dataset."""
import argparse
import json
import os
from pathlib import Path
from time import perf_counter

import torch
from torch import nn
from torchvision import datasets, models, transforms


BACKBONES = {
    "b0": (models.efficientnet_b0, models.EfficientNet_B0_Weights),
    "v2s": (models.efficientnet_v2_s, models.EfficientNet_V2_S_Weights),
    "convnext": (models.convnext_tiny, models.ConvNeXt_Tiny_Weights),
}


def model_for(name, classes, pretrained):
    constructor, weights = BACKBONES[name]
    model = constructor(weights=weights.DEFAULT if pretrained else None)
    model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, classes)
    return model


def loader(root, split, batch, workers, balanced=False, size=224):
    training = split == "train"
    augmentation = [transforms.RandomAffine(5, translate=(0.02, 0.02), scale=(0.97, 1.03)),
                    transforms.ColorJitter(brightness=0.12, contrast=0.12)] if training else []
    transform = transforms.Compose([
        transforms.Grayscale(num_output_channels=3),
        transforms.Resize((size, size)), *augmentation, transforms.ToTensor(),
        transforms.Normalize((0.485, 0.456, 0.406), (0.229, 0.224, 0.225)),
    ])
    data = datasets.ImageFolder(root / split, transform)
    sampler = None
    if training and balanced:
        labels = torch.tensor(data.targets)
        weights = torch.bincount(labels).float().rsqrt()
        sampler = torch.utils.data.WeightedRandomSampler(weights[labels], len(data), replacement=True)
    return torch.utils.data.DataLoader(
        data, batch_size=batch, shuffle=training and sampler is None, sampler=sampler,
        num_workers=workers, pin_memory=True, persistent_workers=workers > 0,
    )


def metrics(confusion):
    tp = confusion.diag()
    precision = tp / confusion.sum(0).clamp_min(1)
    recall = tp / confusion.sum(1).clamp_min(1)
    f1 = 2 * precision * recall / (precision + recall).clamp_min(1e-12)
    return {"accuracy": float(tp.sum() / confusion.sum()), "macro_f1": float(f1.mean()),
            "precision": precision.tolist(), "recall": recall.tolist(), "f1": f1.tolist(),
            "confusion_matrix": confusion.tolist()}


@torch.inference_mode()
def predict(model, batches):
    model.eval()
    targets, logits = [], []
    torch.cuda.synchronize()
    start = perf_counter()
    for x, y in batches:
        with torch.autocast("cuda", dtype=torch.float16):
            logits.append(model(x.cuda(non_blocking=True)).float().cpu())
        targets.append(y)
    torch.cuda.synchronize()
    labels = torch.cat(targets)
    scores = torch.cat(logits)
    count = scores.shape[1]
    confusion = torch.bincount(count * labels + scores.argmax(1), minlength=count**2).reshape(count, count)
    return metrics(confusion), labels, scores, (perf_counter() - start) / len(labels)


def save(state, path):
    temporary = path.with_suffix(".tmp")
    torch.save(state, temporary)
    os.replace(temporary, path)


def fit(args):
    if not torch.cuda.is_available():
        raise RuntimeError("A CUDA-enabled PyTorch installation is required")
    torch.manual_seed(42)
    torch.set_float32_matmul_precision("high")
    args.output.mkdir(parents=True, exist_ok=True)
    resume = args.output / "last.pt"
    state = torch.load(resume, map_location="cpu", weights_only=True) if resume.exists() else None
    batch = args.batch
    classes = json.loads((args.dataset / "labels.json").read_text(encoding="utf-8"))
    initial = torch.load(args.initialize, map_location="cpu", weights_only=True) if args.initialize and state is None else None
    model = model_for(args.model, len(classes), pretrained=state is None and initial is None).to(device="cuda", memory_format=torch.channels_last)
    if initial:
        if initial["classes"] != classes or initial["model"] != args.model:
            raise ValueError("Initial checkpoint architecture or labels differ")
        model.load_state_dict(initial["weights"])
    if state:
        if state.get("size", 224) != args.size or state.get("loss", "smoothed") != args.loss:
            raise ValueError("Checkpoint resolution or loss differs")
        if state["classes"] != classes or state["model"] != args.model:
            raise ValueError("Checkpoint architecture or label order differs")
        model.load_state_dict(state["weights"])
    optimizer = torch.optim.AdamW([
        {"params": model.features.parameters(), "lr": args.lr},
        {"params": model.classifier.parameters(), "lr": args.lr * 4},
    ], weight_decay=0.01)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode="max", patience=3)
    scaler = torch.amp.GradScaler("cuda")

    history = state["history"] if state else []
    best = tuple(state["best"]) if state else (-1, -1)
    stale = state["stale"] if state else 0
    if state:
        optimizer.load_state_dict(state["optimizer"])
        scheduler.load_state_dict(state["scheduler"])
        scaler.load_state_dict(state["scaler"])
    while batch > 0:
        try:
            model.train()
            with torch.autocast("cuda", dtype=torch.float16):
                probe = model(torch.rand(batch, 3, args.size, args.size, device="cuda").contiguous(memory_format=torch.channels_last))
            scaler.scale(probe.mean()).backward()
            model.zero_grad(set_to_none=True)
            break
        except torch.cuda.OutOfMemoryError:
            model.zero_grad(set_to_none=True)
            batch //= 2
        torch.cuda.empty_cache()
    if batch == 0:
        raise RuntimeError("Model does not fit in GPU memory at batch size one")
    accumulation = max(1, (args.effective_batch + batch - 1) // batch)
    training = loader(args.dataset, "train", batch, args.workers,
                      balanced=args.loss == "smoothed", size=args.size)
    validation = loader(args.dataset, "validation", batch, args.workers, size=args.size)
    class_weights = torch.bincount(torch.tensor(training.dataset.targets)).float().rsqrt()
    class_weights = (class_weights / class_weights.mean()).cuda()
    criterion = nn.CrossEntropyLoss(
        weight=class_weights if args.loss == "weighted" else None,
        label_smoothing=0.05 if args.loss == "smoothed" else 0.0,
    )
    if training.dataset.classes != classes or validation.dataset.classes != classes:
        raise ValueError("Folder order differs from labels.json")
    print(f"{torch.cuda.get_device_name()} | {args.model} | batch {batch} | accumulate {accumulation}", flush=True)
    for epoch in range(len(history), args.epochs):
        torch.cuda.reset_peak_memory_stats()
        start = perf_counter()
        model.train()
        model.features.requires_grad_(epoch > 0)
        if epoch == 0:
            model.features.eval()
        optimizer.zero_grad(set_to_none=True)
        loss_sum = 0.0
        for index, (x, y) in enumerate(training):
            group = min(accumulation, len(training) - (index // accumulation) * accumulation)
            with torch.autocast("cuda", dtype=torch.float16):
                result = model(x.cuda(non_blocking=True).contiguous(memory_format=torch.channels_last))
                target = y.cuda(non_blocking=True)
                if args.loss == "focal":
                    ce = nn.functional.cross_entropy(result, target, reduction="none")
                    loss = ((1 - (-ce).exp()).square() * ce * class_weights[target]).mean()
                else:
                    loss = criterion(result, target)
            scaler.scale(loss / group).backward()
            if (index + 1) % accumulation == 0 or index + 1 == len(training):
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad(set_to_none=True)
            loss_sum += loss.detach()
        report, _, _, latency = predict(model, validation)
        score = (report["macro_f1"], report["accuracy"])
        scheduler.step(score[0])
        entry = {"epoch": epoch + 1, "train_loss": float(loss_sum / len(training)),
                 "validation": report, "validation_ms_per_image": latency * 1000,
                 "seconds": perf_counter() - start, "peak_allocated_mib": torch.cuda.max_memory_allocated() / 2**20}
        history.append(entry)
        print(json.dumps(entry), flush=True)
        improved = score > best
        if improved:
            best, stale = score, 0
            save({"weights": model.state_dict(), "classes": classes, "model": args.model,
                  "validation": report, "size": args.size, "loss": args.loss}, args.output / "best.pt")
        else:
            stale += 1
        save({"weights": model.state_dict(), "optimizer": optimizer.state_dict(),
              "scheduler": scheduler.state_dict(), "scaler": scaler.state_dict(),
              "classes": classes, "model": args.model, "history": history,
              "best": best, "stale": stale, "size": args.size, "loss": args.loss}, resume)
        (args.output / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
        if stale >= args.patience:
            break
    (args.output / "completed.json").write_text(
        json.dumps({"epochs_completed": len(history), "validation_best_macro_f1": best[0],
                    "validation_best_accuracy": best[1], "batch_size": batch,
                    "gradient_accumulation": accumulation}, indent=2),
        encoding="utf-8",
    )
    if args.model == "convnext" and all(
        (args.output.parent / f"torch_{name}" / "completed.json").exists() for name in BACKBONES
    ):
        (args.output.parent / "torch_sweep_finished.json").write_text(
            json.dumps({"dataset": str(args.dataset), "completed": list(BACKBONES)}),
            encoding="utf-8",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=BACKBONES, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--effective-batch", type=int, default=24)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--patience", type=int, default=10)
    parser.add_argument("--size", type=int, choices=(224, 256, 320, 384), default=224)
    parser.add_argument("--initialize", type=Path)
    parser.add_argument("--loss", choices=("smoothed", "weighted", "focal"), default="smoothed")
    parser.add_argument("--lr", type=float, default=0.00015)
    fit(parser.parse_args())
