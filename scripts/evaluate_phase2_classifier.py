"""Calibrate a selected classifier and evaluate it once on its untouched test fold."""
import argparse
import json
from pathlib import Path

import torch
from torch.nn.functional import cross_entropy

from train_phase2 import loader, model_for, predict


def confidence_metrics(logits, labels, temperature):
    probabilities = (logits / temperature).softmax(1)
    confidence, predictions = probabilities.max(1)
    correct = predictions == labels
    bins = (confidence * 15).long().clamp(max=14)
    ece = torch.tensor(0.0)
    for index in range(15):
        selected = bins == index
        if selected.any():
            ece += selected.float().mean() * (correct[selected].float().mean() - confidence[selected].mean()).abs()
    one_hot = torch.nn.functional.one_hot(labels, probabilities.shape[1])
    return {"nll": float(cross_entropy(logits / temperature, labels)), "ece_15_bins": float(ece),
            "brier": float((probabilities - one_hot).square().sum(dim=1).mean())}


def calibrate(logits, labels):
    log_temperature = torch.tensor(0.0, requires_grad=True)
    optimizer = torch.optim.LBFGS([log_temperature], max_iter=50, line_search_fn="strong_wolfe")
    def closure():
        optimizer.zero_grad()
        loss = cross_entropy(logits / log_temperature.clamp(-3, 3).exp(), labels)
        loss.backward()
        return loss
    optimizer.step(closure)
    return float(log_temperature.detach().clamp(-3, 3).exp())


def run(dataset, checkpoint, output, ood_dataset=None):
    if output.exists():
        raise FileExistsError(output)
    state = torch.load(checkpoint, map_location="cpu", weights_only=True)
    model = model_for(state["model"], len(state["classes"]), pretrained=False).cuda()
    model.load_state_dict(state["weights"])
    calibration = loader(dataset, "calibration", 8, 0)
    if calibration.dataset.classes != state["classes"]:
        raise ValueError("Calibration label order differs")
    _, labels, logits, _ = predict(model, calibration)
    temperature = calibrate(logits.clone(), labels.clone())
    # Quantile defines a low-confidence research abstention policy on known inputs.
    # It requires separate OOD evaluation before use on unfamiliar inputs.
    cutoff = float(torch.quantile((logits / temperature).softmax(1).amax(1), 0.05))
    test = loader(dataset, "test", 8, 0)
    if test.dataset.classes != state["classes"]:
        raise ValueError("Test label order differs")
    torch.cuda.reset_peak_memory_stats()
    report, labels, logits, latency = predict(model, test)
    confidence, predictions = (logits / temperature).softmax(1).max(1)
    accepted = confidence >= cutoff
    report.update(
        classes=state["classes"], test_images=len(labels), temperature=temperature,
        cutoff=cutoff, test_coverage=float(accepted.float().mean()),
        accepted_accuracy=float((predictions[accepted] == labels[accepted]).float().mean()) if accepted.any() else None,
        uncalibrated=confidence_metrics(logits, labels, 1.0),
        calibrated=confidence_metrics(logits, labels, temperature),
        validation=state["validation"], test_ms_per_image=latency * 1000,
        gpu_peak_allocated_mib=torch.cuda.max_memory_allocated() / 2**20,
    )
    if ood_dataset is not None:
        outside = loader(ood_dataset, "test", 8, 0)
        _, _, outside_logits, _ = predict(model, outside)
        outside_confidence = (outside_logits / temperature).softmax(1).amax(1)
        ranks = confidence[:, None] - outside_confidence[None, :]
        report["ood"] = {
            "cases": len(outside_confidence),
            "rejection_rate": float((outside_confidence < cutoff).float().mean()),
            "roc_auc": float(((ranks > 0).float() + 0.5 * (ranks == 0)).mean()),
            "proxy_classes": outside.dataset.classes,
        }
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dataset", "checkpoint", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--ood-dataset", type=Path)
    args = parser.parse_args()
    run(args.dataset, args.checkpoint, args.output, args.ood_dataset)
