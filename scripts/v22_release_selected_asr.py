"""Resolve an exported ASR by its immutable inference-file hashes on Kaggle."""

import hashlib
import math
from pathlib import Path


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def validate(record):
    if (
        record.get("kind") not in {"qwen", "whisper"}
        or not all(
            record.get(key) for key in ("name", "revision", "licence", "release_date")
        )
        or record["release_date"][:10] >= "2026-10-26"
        or type(record.get("parameters_conservative")) is not int
        or not 0 < record["parameters_conservative"] < 6_000_000_000 - 4_411_424_256
    ):
        raise ValueError(
            "Require an eligible ASR within the conservative parameter budget"
        )
    pins = record.get("files_sha256", {})
    if "config.json" not in pins or not any(
        name.endswith(".safetensors") for name in pins
    ):
        raise ValueError("Require complete inference configuration and tensor pins")
    for name, value in pins.items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or not value:
            raise ValueError("Invalid selected ASR file pin")
    return {
        key: record[key]
        for key in ("name", "kind", "revision", "licence", "release_date")
    }


def locate(inputs, record):
    from count_model_tensors import read_headers

    validate(record)
    matches = []
    for config in Path(inputs).rglob("config.json"):
        if digest(config) != record["files_sha256"]["config.json"]:
            continue
        root = config.parent.resolve()
        for name, expected in record["files_sha256"].items():
            path = (root / name).resolve()
            if (
                not path.is_relative_to(root)
                or not path.is_file()
                or digest(path) != expected
            ):
                break
        else:
            matches.append(root)
    if len(matches) != 1:
        raise ValueError("Require one exact selected ASR export")
    tensors, _ = read_headers(matches[0])
    if (
        any(tensor["dtype"] != "F16" for tensor in tensors.values())
        or sum(math.prod(tensor["shape"]) for tensor in tensors.values())
        != record["parameters_conservative"]
    ):
        raise ValueError("Selected ASR dtype or conservative count differs from export")
    return matches[0]
