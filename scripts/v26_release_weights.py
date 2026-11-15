"""Bind verified inference exports to a fresh config-driven release source.

Controller/config and research-reference changes require new parity. The model
identity remains bound to the exact prior export; this module grants no parity,
controller-freeze or sealing approval.
"""

import copy
import json
import re
import shutil
from pathlib import Path

from v20_g1_evaluate import verify_files
from v24_release_collect import COUNTS, verify_model
from v24_release_prepare import safe_name
from v24_release_worker import digest
from v26_release_config import CONFIG_PATH, read_config, runtime_selection

from lifemate.run_io import atomic_json

MATCHED = (
    "format", "base_model", "checkpoint_spec_sha256", "qualification_panel",
    "packages", "tooling_packages", "watchdog_seconds", "internal_seconds", "context_limit",
)


def bind_export(source, exported, export_sha256):
    """Prepare a qualification manifest without carrying forward any old proof."""
    if (source.get("status") != "source-only" or "models" in source
            or "weights_export_sha256" in source or not source.get("source_commit")
            or source.get("controller_config") != CONFIG_PATH
            or CONFIG_PATH not in source.get("source_sha256", {})):
        raise ValueError("Require fresh config-driven source before model binding")
    if (exported.get("status") != "qualification"
            or not isinstance(export_sha256, str)
            or re.fullmatch(r"[a-f0-9]{64}", export_sha256) is None):
        raise ValueError("Require the exact unsealed inference export")
    if any(key not in source or key not in exported or source[key] != exported[key]
           for key in MATCHED):
        raise ValueError("Export changed checkpoint, runtime or qualification panel")
    models = exported.get("models", {})
    if (set(models) != set(COUNTS)
            or any(models[name].get("parameters_conservative") != count
                   for name, count in COUNTS.items())):
        raise ValueError("Require the two supported inference models")
    result = copy.deepcopy(source)
    result.update(status="qualification", models=copy.deepcopy(models),
                  weights_export_sha256=export_sha256)
    return result


def materialize(source, exported, output, export_sha256):
    """Copy pinned source and verified weights into a new qualification context.

    A source-only manifest is bound here. An already-bound manifest must match
    that same binding exactly and retains its original bytes for remote parity.
    Input directories are never changed, and unpinned source files are omitted.
    The caller checks local disk policy before making a large local copy.
    """
    source, exported, output = (Path(p).resolve() for p in (source, exported, output))
    if output.exists() or output.is_relative_to(source) or output.is_relative_to(exported):
        raise ValueError("Never overwrite or nest a qualification context")
    if digest(exported / "release.json") != export_sha256:
        raise ValueError("Mounted model export differs from its registered pin")
    prior = json.loads((exported / "release.json").read_text())
    source_bytes = (source / "release.json").read_bytes()
    current = json.loads(source_bytes)
    if current.get("status") == "qualification":
        unbound = copy.deepcopy(current)
        unbound.pop("models", None)
        unbound.pop("weights_export_sha256", None)
        unbound["status"] = "source-only"
        bound = bind_export(unbound, prior, export_sha256)
        if bound != current:
            raise ValueError("Qualification source changed its registered model binding")
    else:
        bound = bind_export(current, prior, export_sha256)
    selected = runtime_selection(source, bound, require_models=False)
    if "controller_config" in prior:
        weights = runtime_selection(exported, prior)["weights"]
    else:
        weights = {name: exported / "package/models" / name for name in COUNTS}
    destinations = {name: Path(relative)
                    for name, relative in read_config(source, bound)["weights"].items()}
    if any(selected["weights"][name] != source / relative
           for name, relative in destinations.items()):
        raise ValueError("Configured weight paths must not use source-tree symlinks")
    for name in bound["source_sha256"]:
        safe_name(name)
        if not (source / name).resolve().is_relative_to(source):
            raise ValueError("Pinned source escapes its release")
        if any(Path(name) == path or Path(name).is_relative_to(path)
               or path.is_relative_to(name) for path in destinations.values()):
            raise ValueError("Configured weight directory overlaps pinned source")
    verify_files(source, bound["source_sha256"])
    for name in COUNTS:
        if not weights[name].resolve().is_relative_to(exported):
            raise ValueError("Exported weights escape their release")
        verify_model(weights[name], bound["models"][name])
    output.mkdir(parents=True)
    for name in bound["source_sha256"]:
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / name, target)
    for name, relative in destinations.items():
        shutil.copytree(weights[name], output / relative)
        verify_model(output / relative, bound["models"][name])
    verify_files(output, bound["source_sha256"])
    if current.get("status") == "qualification":
        (output / "release.json").write_bytes(source_bytes)
    else:
        atomic_json(output / "release.json", bound)
    return output
