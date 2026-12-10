"""Verify or restore a registered checkpoint from an authorized local backup."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config" / "model_registry.json"


def verify(path, expected):
    with path.open("rb") as stream:
        if stream.read(128).startswith(b"version https://git-lfs.github.com/spec/v1"):
            raise ValueError("Git LFS pointer supplied instead of the checkpoint")
        stream.seek(0)
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != expected:
        raise ValueError("Checkpoint SHA-256 does not match the registry")


def restore(root, spec, source):
    root = root.resolve()
    target = (root / spec["checkpoint"]).resolve()
    if not target.is_relative_to(root):
        raise ValueError("Checkpoint target is outside the model root")
    expected = spec["sha256"]
    if source is None:
        verify(target, expected)
        return target
    verify(source, expected)
    if target.exists():
        verify(target, expected)
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".restore-", delete=False) as stream:
        temporary = Path(stream.name)
    try:
        shutil.copyfile(source, temporary)
        verify(temporary, expected)
        try:
            os.link(temporary, target)
        except FileExistsError:
            verify(target, expected)
    finally:
        temporary.unlink(missing_ok=True)
    return target


def main():
    models = json.loads(REGISTRY.read_text(encoding="utf-8"))["models"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=models, default="phase3")
    parser.add_argument("--source", type=Path)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        target = restore(args.root, models[args.model], args.source)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Checkpoint unavailable: {error}\n")
    print(f"Checkpoint verified: {target}")


if __name__ == "__main__":
    main()
