"""Prepare a weights-free, four-layout engine probe without uploading anything."""

import argparse
import hashlib
import json
import shutil
import subprocess
import tarfile
from pathlib import Path

from autopilot_state import atomic_write, now
from kaggle_preflight import preflight

SETUP = """import hashlib
import json
import os
import tarfile
from pathlib import Path

WORK = Path.cwd()
INPUT = WORK.parent / "input"
TEMP = WORK.parent / "temp" / "engine-probe"
TEMP.mkdir(parents=True, exist_ok=False)
manifests = list(INPUT.rglob("probe-manifest.json"))
for index, archive in enumerate(INPUT.rglob("*.tar.gz")):
    destination = TEMP / str(index)
    destination.mkdir()
    with tarfile.open(archive) as stream:
        stream.extractall(destination, filter="data")
    manifests.extend(destination.rglob("probe-manifest.json"))
assert len(manifests) == 1, "Ambiguous engine probe input"
manifest_path = manifests[0]
manifest = json.loads(manifest_path.read_text())
PAYLOAD = manifest_path.parent
for name, digest in manifest["files_sha256"].items():
    target = PAYLOAD / name
    assert target.resolve().is_relative_to(PAYLOAD.resolve())
    assert hashlib.sha256(target.read_bytes()).hexdigest() == digest
CONFIG = PAYLOAD / "probe-config.json"
prepared = {"config": json.loads(CONFIG.read_text())}
assert prepared["config"]["startup_limit_seconds"] == 90
assert prepared["config"]["quality_evaluation"] is False
"""


def prepare(control, output, ident):
    control, output = Path(control), Path(output)
    if output.exists():
        raise ValueError("Preserve existing probe artifacts")
    run = json.loads((control / "results/b1-fla.run.json").read_text())
    model = run["models"]["llm"]
    runtime = run["config"]["device"]
    config = {
        "id": ident,
        "startup_limit_seconds": 90,
        "quality_evaluation": False,
        "python_version": runtime["python_version"],
        "runtime": {
            **runtime["packages"],
            "torch": runtime["torch_version"],
            "huggingface-hub": "1.10.1",
        },
        "model": {
            "repo_id": model["manifest"]["repo_id"],
            "revision": model["manifest"]["revision"],
            "tensor_elements": model["tensor_elements_conservative"],
            "license": model["manifest"]["license"],
            "files_sha256": {
                key: value
                for key, value in model["files_sha256"].items()
                if key != "download-manifest.json"
            },
        },
    }
    payload = output / "payload"
    payload.mkdir(parents=True)
    atomic_write(payload / "probe-config.json", config)
    sources = {
        "cuda_engine_probe.py": "scripts/cuda_engine_probe.py",
        "count_model_tensors.py": "scripts/count_model_tensors.py",
        **{
            "src/lifemate/" + name: "src/lifemate/" + name
            for name in ("__init__.py", "data.py", "run_io.py")
        },
    }
    for relative, source in sources.items():
        target = payload / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    hashes = {
        str(path.relative_to(payload)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(payload.rglob("*"))
        if path.is_file()
    }
    atomic_write(payload / "probe-manifest.json", {"files_sha256": hashes})
    dataset = output / "dataset"
    dataset.mkdir()
    with tarfile.open(dataset / "engine-probe.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    kernel = output / "kernel"
    kernel.mkdir()
    run_cell = """import subprocess
import sys
environment = dict(os.environ, PYTHONPATH=str(PAYLOAD / "src"))
result = subprocess.run(
    [sys.executable, str(PAYLOAD / "cuda_engine_probe.py"), str(CONFIG), str(WORK)],
    env=environment, timeout=840, check=True,
)
"""
    notebook = {
        "cells": [
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {"tags": ["lifemate-preflight"]} if index == 0 else {},
                "outputs": [],
                "source": source.splitlines(keepends=True),
            }
            for index, source in enumerate((SETUP, run_cell))
        ],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    atomic_write(kernel / "notebook.ipynb", notebook)
    checked = preflight(kernel / "notebook.ipynb", dataset)
    atomic_write(output / "preflight-ready.json", checked)
    record = {
        "id": ident,
        "status": "PREPARED-NOT-PUSHED",
        "platform": "kaggle",
        "quality_evaluation": False,
        "samples": 0,
        "gpu_budget_seconds": 900,
        "gpu_hours_estimate": 0.25,
        "created_at": now(),
        "source_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "frozen_source_sha256": hashes,
        "notebook_sha256": checked["notebook_sha256"],
        "archive_sha256": hashlib.sha256(
            (dataset / "engine-probe.tar.gz").read_bytes()
        ).hexdigest(),
        "preflight_layouts": len(checked["layouts"]),
        "startup_limit_seconds": 90,
        "model_loaded_on_mac": False,
    }
    atomic_write(output / "run.json", record)
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--id", required=True)
    arguments = parser.parse_args()
    print(json.dumps(prepare(arguments.control, arguments.output, arguments.id)))
