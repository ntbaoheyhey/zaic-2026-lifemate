"""Hash-bound v26 controller flags and inference weight locations.

This module is staged independently of S1. The final entrypoint can consume the
selection only after D's controller is frozen and the v26 parity proofs pass.
"""

import hashlib
import json
from pathlib import Path, PurePosixPath

CONFIG_PATH = "config/controller.json"
FLAGS = ("recover_empty_search", "date_table", "untranslated_fallback")
DEFAULT_WEIGHTS = {"llm": "package/models/llm", "asr": "package/models/asr"}


def _relative_path(value):
    if not isinstance(value, str) or not value or "\\" in value or "\0" in value:
        raise ValueError("Weight paths must be relative POSIX paths")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or not path.parts or ":" in value:
        raise ValueError("Weight paths must stay inside the release")
    return str(path)


def configuration(flags, weights=None, *, max_recovery_calls=3):
    """Build a new config from D's defaults or A's final flag selection."""
    if not isinstance(flags, dict) or set(flags) != set(FLAGS):
        raise ValueError("Require exactly the three v26 controller flags")
    if any(type(flags[name]) is not bool for name in FLAGS):
        raise ValueError("Controller flags must be booleans")
    if type(max_recovery_calls) is not int or max_recovery_calls not in (1, 2, 3):
        raise ValueError("max_recovery_calls must be an integer from 1 to 3")
    weights = DEFAULT_WEIGHTS if weights is None else weights
    if not isinstance(weights, dict) or set(weights) != {"llm", "asr"}:
        raise ValueError("Require both inference weight locations")
    paths = {name: _relative_path(weights[name]) for name in ("llm", "asr")}
    llm, asr = (PurePosixPath(paths[name]) for name in ("llm", "asr"))
    if llm == asr or llm in asr.parents or asr in llm.parents:
        raise ValueError("LLM and ASR weight directories must be separate")
    return {
        "format": "v26-controller",
        "flags": {name: flags[name] for name in FLAGS},
        "max_recovery_calls": max_recovery_calls,
        "weights": paths,
    }


def read_config(directory, release):
    """Read the config whose bytes are pinned by this release manifest."""
    if release.get("controller_config") != CONFIG_PATH:
        raise ValueError("Release must declare config/controller.json")
    expected = release.get("source_sha256", {}).get(CONFIG_PATH)
    if not isinstance(expected, str) or len(expected) != 64:
        raise ValueError("Controller config must be hash-bound to the release")
    directory = Path(directory).resolve()
    path = (directory / CONFIG_PATH).resolve()
    if not path.is_relative_to(directory):
        raise ValueError("Controller config escapes the release")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Controller config changed after release qualification")
    value = json.loads(raw)
    if (
        not isinstance(value, dict)
        or set(value) != {"format", "flags", "max_recovery_calls", "weights"}
        or value["format"] != "v26-controller"
    ):
        raise ValueError("Unsupported controller config format")
    return configuration(
        value["flags"], value["weights"], max_recovery_calls=value["max_recovery_calls"]
    )


def runtime_selection(directory, release, *, require_models=True):
    """Resolve one shared CLI/notebook selection without altering the manifest.

    Weight tensor hashes, parameter counts and eligibility remain verified by
    the release entrypoint against release['models']; this only selects paths.
    """
    directory = Path(directory).resolve()
    config = read_config(directory, release)
    weights = {}
    for name, relative in config["weights"].items():
        path = (directory / relative).resolve()
        if not path.is_relative_to(directory) or path == directory:
            raise ValueError("Inference weights escape the release")
        if require_models and not path.is_dir():
            raise ValueError("Missing inference weights: " + name)
        weights[name] = path
    llm, asr = weights["llm"], weights["asr"]
    if llm == asr or llm.is_relative_to(asr) or asr.is_relative_to(llm):
        raise ValueError("Resolved inference weight directories must be separate")
    return {
        "controller": {
            **release["controller"], **config["flags"],
            "max_recovery_calls": config["max_recovery_calls"],
        },
        "weights": weights,
        "config_sha256": release["source_sha256"][CONFIG_PATH],
    }
