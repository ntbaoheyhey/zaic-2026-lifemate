"""Validate and adopt one immutable GPU merge without changing frozen source."""

import json
import math
import re
import shutil
from pathlib import Path

from count_model_tensors import read_headers
from v20_g1_evaluate import verify_files
from v24_release_worker import digest

from lifemate.run_io import atomic_json

COUNTS = {"llm": 4_411_424_256, "asr": 1_543_304_960}


def merge_contract(source, qualified, result, runtime):
    """Only the verified merged model records may differ from the staged source."""
    if source.get("status") != "source-only" or qualified.get("status") != "qualification":
        raise ValueError("Require a source-only context and an unsealed GPU export")
    source_fields = {k: v for k, v in source.items() if k != "status"}
    qualified_fields = {k: v for k, v in qualified.items() if k not in {"status", "models"}}
    if source_fields != qualified_fields or not source.get("source_commit"):
        raise ValueError("GPU merge changed frozen source or controller settings")
    models = qualified.get("models", {})
    if (set(models) != set(COUNTS) or result.get("models") != models
            or result.get("source_commit") != source["source_commit"]
            or result.get("status") != "MERGED_INFERENCE_ONLY"
            or result.get("total_parameters_conservative") != sum(COUNTS.values())
            or result.get("base_weights_exported") is not False
            or result.get("parity_measured") is not False):
        raise ValueError("Incomplete merge identity or unexpected model export")
    if (runtime.get("visible_devices") != 1 or runtime.get("mode") != "merge"
            or "T4" not in runtime.get("gpu", "")
            or runtime.get("torch", "").split("+")[0] != source["packages"]["torch"]):
        raise ValueError("Merge must use the pinned PyTorch family on one T4")
    for name, model in models.items():
        pins, sizes = model.get("files_sha256", {}), model.get("files_bytes", {})
        if (model.get("parameters_conservative") != COUNTS[name]
                or not pins or set(pins) != set(sizes)
                or "config.json" not in pins
                or not any(key.endswith(".safetensors") for key in pins)):
            raise ValueError("Require exact model hashes, byte sizes and conservative count")
        for key, pin in pins.items():
            path = Path(key)
            if (path.is_absolute() or ".." in path.parts or str(path) != key
                    or "\\" in key or not re.fullmatch(r"[a-f0-9]{64}", pin)
                    or type(sizes[key]) is not int or sizes[key] <= 0):
                raise ValueError("Unsafe or incomplete model file identity")
    return sum(sum(model["files_bytes"].values()) for model in models.values())


def verify_model(root, record):
    root = Path(root)
    actual = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if actual != set(record["files_sha256"]) or any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("Model tree contains missing or unexpected files")
    for name, size in record["files_bytes"].items():
        if (root / name).stat().st_size != size:
            raise ValueError("Model download has the wrong size")
    verify_files(root, record["files_sha256"])
    tensors, _ = read_headers(root)
    if (any(t["dtype"] != "F16" for t in tensors.values())
            or sum(math.prod(t["shape"]) for t in tensors.values())
            != record["parameters_conservative"]):
        raise ValueError("Downloaded model tensors differ from the GPU receipt")


def adopt(context, downloaded, qualified_path, result_path, runtime_path):
    """Validate all bytes first; then move only inference model files into context."""
    context, downloaded = Path(context), Path(downloaded)
    qualified_path = Path(qualified_path)
    source = json.loads((context / "release.json").read_text())
    qualified = json.loads(qualified_path.read_text())
    result = json.loads(Path(result_path).read_text())
    runtime = json.loads(Path(runtime_path).read_text())
    merge_contract(source, qualified, result, runtime)
    if digest(qualified_path) != result["release_sha256"]:
        raise ValueError("Qualified release differs from the GPU merge receipt")
    verify_files(context, source["source_sha256"])
    destination = context / "package/models"
    if destination.exists():
        raise ValueError("Never replace staged inference weights")
    if not downloaded.is_dir() or {p.name for p in downloaded.iterdir()} != set(COUNTS):
        raise ValueError("Require exactly the two inference model directories")
    for name in COUNTS:
        verify_model(downloaded / name, qualified["models"][name])
    # A move avoids retaining a second large local export after verification.
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(downloaded), destination)
    atomic_json(context / "release.json", qualified)
    if digest(context / "release.json") != result["release_sha256"]:
        raise ValueError("Qualified release serialization changed")
    return {"status": "MERGED_WEIGHTS_VERIFIED", "source_commit": source["source_commit"],
            "release_sha256": result["release_sha256"],
            "models": qualified["models"], "parity_measured": False}
