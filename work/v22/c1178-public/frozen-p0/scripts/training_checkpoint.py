"""Immutable optimizer-boundary checkpoints for a future custom MLX trainer.

Stock mlx-lm adapter resume is insufficient: it loses optimizer moments, random
state and data position. This module preserves those trees without pickle or
dtype conversion. Integration with the full training loop is still required.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import tempfile
from pathlib import Path

from autopilot_state import locked


def _hash(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _encode(value, arrays):
    import mlx.core as mx

    if isinstance(value, mx.array):
        key = f"tensor_{len(arrays)}"
        arrays[key] = value
        return {"kind": "tensor", "key": key}
    if type(value) in (list, tuple):
        return {
            "kind": type(value).__name__,
            "items": [_encode(v, arrays) for v in value],
        }
    if type(value) is dict and all(type(k) is str for k in value):
        return {
            "kind": "dict",
            "items": [[k, _encode(v, arrays)] for k, v in value.items()],
        }
    if value is None or type(value) in (str, bool, int, float):
        if type(value) is float and not math.isfinite(value):
            raise ValueError("Nonfinite checkpoint scalar")
        return {"kind": "scalar", "value": value}
    raise TypeError(f"Unsupported checkpoint value: {type(value).__name__}")


def _decode(node, arrays):
    kind = node["kind"]
    if kind == "tensor":
        return arrays[node["key"]]
    if kind == "scalar":
        return node["value"]
    if kind == "dict":
        return {k: _decode(v, arrays) for k, v in node["items"]}
    if kind in ("list", "tuple"):
        values = [_decode(v, arrays) for v in node["items"]]
        return tuple(values) if kind == "tuple" else values
    raise ValueError("Unknown checkpoint tree node")


def validate_progress(progress):
    """Save only after optimizer update; never silently drop pending gradients."""
    for name in ("optimizer_steps", "epoch", "cursor", "pending_microbatches"):
        if type(progress.get(name)) is not int or progress[name] < 0:
            raise ValueError(f"Invalid progress field {name}")
    if progress["pending_microbatches"] != 0:
        raise ValueError("Checkpoint requires an optimizer boundary")
    order = progress.get("example_order")
    if (
        not isinstance(order, list)
        or not order
        or any(type(i) is not int for i in order)
        or sorted(order) != list(range(len(order)))
        or progress["cursor"] > len(order)
    ):
        raise ValueError("Data order must be a complete permutation with valid cursor")


def save_checkpoint(path, *, provenance, progress, trees):
    """Publish an entire directory atomically; existing checkpoints are immutable.

    Caller must include schedule/config/source/model/data hashes in provenance,
    all early-stopping counters in progress, and all host RNG states in trees.
    MLX RNG must be captured after evaluation if evaluation consumes randomness.
    """
    import mlx.core as mx

    validate_progress(progress)
    if not provenance or not isinstance(provenance, dict):
        raise ValueError("Nonempty provenance required")
    required = {"adapter", "optimizer", "mlx_rng", "host_rng"}
    if not required <= trees.keys():
        raise ValueError("Missing adapter/optimizer/random state")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with locked(path):
        if path.exists():
            raise FileExistsError(path)
        temporary = Path(tempfile.mkdtemp(prefix=f".{path.name}-", dir=path.parent))
        try:
            arrays = {}
            structure = _encode(trees, arrays)
            if not arrays:
                raise ValueError("Checkpoint requires tensor state")
            mx.eval(list(arrays.values()))
            weights = temporary / "state.safetensors"
            mx.save_safetensors(str(weights), arrays)
            metadata = {
                "version": 1,
                "provenance": provenance,
                "progress": progress,
                "tree": structure,
                "tensors_sha256": _hash(weights),
            }
            manifest = temporary / "checkpoint.json"
            manifest.write_text(json.dumps(metadata, allow_nan=False, indent=2) + "\n")
            for file in (weights, manifest):
                with file.open("rb") as stream:
                    os.fsync(stream.fileno())
            os.rename(temporary, path)
            fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            if temporary.exists():
                shutil.rmtree(temporary)


def load_checkpoint(path, *, provenance):
    """Verify before restoring; caller applies returned trees to a fresh trainer."""
    import mlx.core as mx

    path = Path(path)
    manifest = json.loads((path / "checkpoint.json").read_text())
    if manifest["version"] != 1 or manifest["provenance"] != provenance:
        raise ValueError("Checkpoint version/provenance mismatch")
    validate_progress(manifest["progress"])
    weights = path / "state.safetensors"
    if _hash(weights) != manifest["tensors_sha256"]:
        raise ValueError("Checkpoint tensors failed integrity check")
    trees = _decode(manifest["tree"], mx.load(str(weights)))
    return manifest["progress"], trees
