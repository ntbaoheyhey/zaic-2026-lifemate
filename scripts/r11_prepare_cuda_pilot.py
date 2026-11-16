"""Prepare the measured eight-update CUDA pilot without claiming or uploading."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import tarfile
from pathlib import Path

from kaggle_preflight import preflight
from r11_prepare_generation import MODEL_METADATA, cell
from r11_rationalize import digest
from r11_run_cuda_pilot import verify_bundle
from render_fewshot_training import verify_paths

from lifemate.run_io import atomic_json, timestamp


def prepare(job):
    if not re.fullmatch(r"v11-r5-cuda-pilot-[0-9]+", job):
        raise ValueError("Use a separately identified bounded pilot")
    output = Path("outputs/kaggle") / job
    if output.exists():
        raise ValueError("Preserve previous pilot outputs")
    protocol_path = Path("outputs/v11-r5-cuda-pilot-protocol-01.json")
    protocol = json.loads(protocol_path.read_text())
    verify_paths(protocol["input_sha256"])
    probe_path = Path("outputs/kaggle/v11-r5-cuda-probe-02/cuda-probe.json")
    probe = json.loads(probe_path.read_text())
    gate_path = Path("outputs/v11-r28-cuda-probe-gate-01.json")
    gate = json.loads(gate_path.read_text())
    if (
        gate["planned_microbatches"],
        gate["planned_updates"],
        gate["planned_checkpoint_steps"],
    ) != (32, 8, [4, 8]):
        raise ValueError("Measured runtime plan changed")
    payload = output / "payload"
    payload.mkdir(parents=True)
    sources = {
        "pairs.jsonl": "outputs/v11-r5-mixed-e5-cpu-01/train-ready.jsonl",
        "recipe.json": "outputs/v11-r5-mixed-e5-cpu-01/report.json",
        "probe-result.json": gate["probe"],
        "probe-gate.json": str(gate_path),
        "probe-manifest.json": str(probe_path),
    }
    for name, source in sources.items():
        shutil.copy2(source, payload / name)
    for directory in ("scripts", "src/lifemate"):
        target = payload / directory
        target.mkdir(parents=True)
        for path in Path(directory).glob("*.py"):
            shutil.copy2(path, target / path.name)
    manifest = {
        "time": timestamp(),
        "job": job,
        "scope": "Short fixed CUDA pilot; not full training",
        "config": {
            "updates": 8,
            "accumulation": 4,
            "checkpoint_steps": [4, 8],
            "seed": 2026,
            "peak_lr": 1e-5,
            "seconds": 2400,
        },
        "allowed_sources": probe["allowed_sources"],
        "excluded_sources": probe["excluded_sources"],
        "model": probe["model"],
        "requirements": probe["requirements"],
        "asr_parameters": probe["asr_parameters"],
        "worker_seconds": 2400,
        "maximum_notebook_seconds": 2700,
        "reserved_gpu_hours": 1.5,
        "total_pilot_gpu_hours": 2,
        "protocol_sha256": digest(protocol_path),
        "files_sha256": {
            str(p.relative_to(payload)): digest(p)
            for p in payload.rglob("*")
            if p.is_file()
        },
    }
    atomic_json(payload / "cuda-pilot.json", manifest)
    verify_bundle(payload)
    # Keep a small manifest outside staging for retrieval after upload cleanup.
    atomic_json(output / "cuda-pilot.json", manifest)
    upload = output / "upload"
    upload.mkdir()
    with tarfile.open(upload / "bundle.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    setup = f"""import hashlib, json, os, subprocess, sys, tarfile, time
from pathlib import Path
WORK = Path.cwd()
started = time.monotonic()
INPUT = WORK.parent / "input"
TEMP = WORK.parent / "temp" / {job!r}
TEMP.mkdir(parents=True, exist_ok=False)
def sha(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()
for source in INPUT.rglob("*.tar.gz"):
    with tarfile.open(source) as archive:
        if any(n.endswith("/cuda-pilot.json") for n in archive.getnames()):
            archive.extractall(TEMP, filter="data")
matches = {{p.parent.resolve() for root in (INPUT, TEMP) for p in root.rglob("cuda-pilot.json") if sha(p) == {digest(payload / "cuda-pilot.json")!r}}}
if len(matches) != 1: raise ValueError("Exact pilot input missing or ambiguous")
BUNDLE = matches.pop()
sys.path[:0] = [str(BUNDLE / "src"), str(BUNDLE / "scripts")]
from r11_run_cuda_pilot import verify_bundle
manifest = verify_bundle(BUNDLE)
prepared = {{"bundle": BUNDLE, "config": manifest}}
exports = [p for p in INPUT.rglob("run.json") if sha(p) == {manifest["model"]["run_sha256"]!r}]
if len(exports) != 1: raise ValueError("Exact main model metadata missing")
"""
    execution = """def run_stage(command, limit=None, **kwargs):
    remaining = manifest["maximum_notebook_seconds"] - (time.monotonic() - started)
    if remaining <= 0: raise TimeoutError("CUDA pilot notebook budget exhausted")
    return subprocess.run(command, timeout=min(remaining, limit or remaining), check=True, **kwargs)
try:
    with (WORK / "install.log").open("x") as log:
        run_stage([sys.executable, "-m", "pip", "uninstall", "-y", "torchao", "causal-conv1d", "flash-linear-attention", "fla-core"], stdout=log, stderr=subprocess.STDOUT)
        run_stage([sys.executable, "-m", "pip", "install", *[k+"=="+v for k,v in manifest["requirements"].items()]], stdout=log, stderr=subprocess.STDOUT)
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="0,1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
               TOKENIZERS_PARALLELISM="false", PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1",
               PYTHONPATH=str(BUNDLE / "src") + ":" + str(BUNDLE / "scripts"))
    with (WORK / "pilot.log").open("x") as log:
        run_stage([sys.executable, str(BUNDLE / "scripts/r11_run_cuda_pilot.py"), "--bundle", str(BUNDLE),
                   "--input-root", str(INPUT), "--output", str(WORK / "pilot")], limit=manifest["worker_seconds"], env=env, stdout=log, stderr=subprocess.STDOUT)
finally:
    (WORK / "notebook-budget.json").write_text(json.dumps({"seconds":time.monotonic()-started,"maximum_seconds":2700,"gpu_count":2}))
record = json.loads((WORK / "pilot/run.json").read_text())
assert record["status"] == "complete"
print({"status":record["status"],"steps":record["progress"]["optimizer_steps"],"quality_claim":False})
"""
    kernel = output / "kernel"
    kernel.mkdir()
    notebook = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            }
        },
        "cells": [cell(setup, ["lifemate-preflight"]), cell(execution)],
    }
    atomic_json(kernel / "notebook.ipynb", notebook)
    atomic_json(
        output / "preflight.json",
        preflight(kernel / "notebook.ipynb", upload, external_inputs=[MODEL_METADATA]),
    )
    return {"job": job, "layouts": 4, "uploaded": False, "model_loaded": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", required=True)
    print(json.dumps(prepare(parser.parse_args().job)))
