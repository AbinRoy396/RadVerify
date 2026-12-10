"""Report local model readiness without initializing or loading an incompatible fallback."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config/model_registry.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    report = {"registry": str(REGISTRY), "models": {}}
    failed = False
    for name, spec in registry["models"].items():
        checkpoint = ROOT / spec["checkpoint"]
        item = {"checkpoint": str(checkpoint.relative_to(ROOT)), "eligibility": spec.get("eligibility")}
        if not checkpoint.is_file():
            item.update({"ready": False, "reason": "missing_checkpoint"})
            failed = True
        elif checkpoint.stat().st_size < 1024:
            item.update({"ready": False, "reason": "git_lfs_pointer_or_invalid_artifact"})
            failed = True
        else:
            actual = sha256(checkpoint)
            item.update({"ready": actual == spec["sha256"], "sha256": actual, "expected_sha256": spec["sha256"]})
            if not item["ready"]:
                item["reason"] = "checksum_mismatch"
                failed = True
        report["models"][name] = item
    print(json.dumps(report, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
