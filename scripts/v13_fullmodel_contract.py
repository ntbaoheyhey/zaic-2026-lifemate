"""T044 immutable imports, package projection and actual initial-state contracts."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

INNER_MANIFEST_SHA = "9541398c93533c162271f773a609557e26653d8e64cb73f2e4f2b99cc82d7b8b"
INNER_MODULES = (
    "autopilot_state",
    "completion_dataset",
    "multi_epoch_plan",
    "train_lora_cuda",
    "multi_epoch_cuda",
    "p2_training_runtime",
    "p2_fla_runtime",
    "v13_cuda_readiness",
    "v13_continuation_diagnostic",
)
INITIAL_FIELDS = {
    "tensors",
    "non_tensor_sha256",
    "devices",
    "flags",
    "frozen",
    "frozen_devices",
    "metadata",
}


def sha256(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def verify_inventory(root, expected):
    """Verify a closed regular-file inventory before importing any member."""
    root = Path(root).resolve()
    manifest_path = root / "manifest.json"
    if manifest_path.is_symlink() or sha256(manifest_path) != expected:
        raise ValueError("Exact manifest identity differs")
    manifest = json.loads(manifest_path.read_text())
    files = manifest["files_sha256"]
    actual = set()
    for path in root.rglob("*"):
        if "__pycache__" in path.relative_to(root).parts:
            continue
        if path.is_symlink():
            raise ValueError("Payload contains a symbolic link")
        if path.is_file() and path != manifest_path:
            actual.add(str(path.relative_to(root)))
    if actual != set(files):
        raise ValueError("Closed payload inventory differs")
    for name, digest in files.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Unsafe manifest member")
        if sha256(root / name) != digest:
            raise ValueError("Payload member identity differs: " + name)
    return manifest


def verify_inner(root):
    manifest = verify_inventory(root, INNER_MANIFEST_SHA)
    python_names = {
        Path(name).stem for name in manifest["files_sha256"] if name.endswith(".py")
    }
    if python_names != set(INNER_MODULES):
        raise ValueError("Original numerical module inventory differs")
    return manifest


def load_inner(root):
    """Load the original nine modules in dependency order without path insertion."""
    root = Path(root).resolve()
    manifest = verify_inner(root)
    if any(name in sys.modules for name in INNER_MODULES):
        raise ValueError("Numerical module name already imported")
    loaded = {}
    try:
        for name in INNER_MODULES:
            path = root / (name + ".py")
            specification = importlib.util.spec_from_file_location(name, path)
            if specification is None or specification.loader is None:
                raise ValueError("Inner source loader unavailable")
            module = importlib.util.module_from_spec(specification)
            sys.modules[name] = module
            specification.loader.exec_module(module)
            loaded[name] = module
        guard_inner(root, loaded, manifest)
    except BaseException:
        # The names were absent at entry. Remove only our own partial imports.
        for name in INNER_MODULES:
            module = sys.modules.get(name)
            if module is not None and Path(
                getattr(module, "__file__", "")
            ).resolve() == (root / (name + ".py")):
                del sys.modules[name]
        raise
    return loaded


def guard_inner(root, loaded, manifest=None):
    root = Path(root).resolve()
    current = verify_inner(root)
    if manifest is not None and current != manifest:
        raise ValueError("Inner manifest changed after import")
    if set(loaded) != set(INNER_MODULES):
        raise ValueError("Missing immutable numerical module")
    sources = {}
    for name, module in loaded.items():
        path = root / (name + ".py")
        specification = getattr(module, "__spec__", None)
        if (
            sys.modules.get(name) is not module
            or Path(getattr(module, "__file__", "")).resolve() != path
            or specification is None
            or Path(specification.origin).resolve() != path
            or Path(specification.loader.get_filename(name)).resolve() != path
        ):
            raise ValueError("Immutable numerical module origin changed: " + name)
        sources[name] = {
            "path": str(path),
            "sha256": current["files_sha256"][path.name],
        }
    return sources


def project_loader(original, closure, expected):
    """Replace precisely the historical package map with the accepted closure."""
    packages = {name: row["version"] for name, row in closure["packages"].items()}
    old = original["packages"]
    common = old.keys() & packages.keys()
    removed = {name: old[name] for name in old.keys() - packages.keys()}
    added = {name: packages[name] for name in packages.keys() - old.keys()}
    projection = {
        "only_changed_field": "packages",
        "old_count": len(old),
        "effective_count": len(packages),
        "removed": removed,
        "added": added,
        "common_equal": sum(old[name] == packages[name] for name in common),
        "numerical_fields_equal": True,
    }
    if projection != expected or any(old[name] != packages[name] for name in common):
        raise ValueError("Registered package-map projection differs")
    effective = copy.deepcopy(original)
    effective["packages"] = packages
    return effective, projection


def verify_loader(original, effective, closure, expected):
    projected, receipt = project_loader(original, closure, expected)
    if effective != projected:
        raise ValueError("Effective loader changes fields outside package projection")
    return receipt


def actual_initial(audit):
    """Select the original core-created optimizer/scaler boundary exactly once."""
    matches = [
        row["snapshot"]
        for row in audit
        if row.get("kind") == "live_boundary" and row.get("boundary") == "A0"
    ]
    if len(matches) != 1 or set(matches[0]) != INITIAL_FIELDS:
        raise ValueError("Exactly one complete actual A0 boundary required")
    return matches[0]


def compare_initial(default, strict):
    if set(default) != INITIAL_FIELDS or set(strict) != INITIAL_FIELDS:
        raise ValueError("Actual A0 field inventory differs")
    for snapshot, expected in ((default, False), (strict, True)):
        flags = snapshot["flags"]
        if (
            flags.get("deterministic_algorithms") is not expected
            or flags.get("deterministic_warn_only") is not False
            or not snapshot["tensors"]
            or any(
                row.get("finite") is not True for row in snapshot["tensors"].values()
            )
        ):
            raise ValueError("Actual A0 mode or finite-state contract differs")
    left, right = copy.deepcopy(default), copy.deepcopy(strict)
    del left["flags"]["deterministic_algorithms"]
    del right["flags"]["deterministic_algorithms"]
    if left != right:
        raise ValueError("Actual core A0 differs outside the deterministic mode")
    return {
        "exact_except_deterministic_mode": True,
        "excluded_fields": ["flags.deterministic_algorithms"],
    }
