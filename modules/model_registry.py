"""Verify local model identities before any framework deserialization."""
import hashlib
import hmac
import json
from pathlib import Path
from threading import RLock

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config" / "model_registry.json"


def records():
    return json.loads(REGISTRY.read_text(encoding="utf-8"))["models"]


def verified_path(record, root=ROOT):
    path = (root / record["checkpoint"]).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Checkpoint lies outside the workspace")
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    if not hmac.compare_digest(digest.hexdigest(), record["sha256"]):
        raise ValueError("Checkpoint checksum mismatch")
    return path


class Models:
    def __init__(self):
        self._models = {}
        self.lock = RLock()

    def get(self, name, loader):
        with self.lock:
            if name not in self._models:
                spec = records()[name]
                self._models[name] = loader(verified_path(spec), spec)
            return self._models[name]


MODELS = Models()
