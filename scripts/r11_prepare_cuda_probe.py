"""Stage an independent bounded CUDA probe; never claim, upload, or train."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import tarfile
from pathlib import Path

from kaggle_preflight import preflight
from r11_cuda_probe import verify_bundle
from r11_expansion_protocol import require_pilot_gate, training_ids
from r11_mlx_backward_probe import read_training_pair
from r11_pilot_gates import verify_recipe
from r11_prepare_generation import MODEL_METADATA, MODEL_SOURCE, REQUIREMENTS, cell
from r11_rationalize import digest

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp


def prepare(job):
    if not re.fullmatch(r"v11-r5-cuda-probe-[0-9]+", job):
        raise ValueError("Use an independently identified diagnostic job")
    output = Path("outputs/kaggle") / job
    if output.exists():
        raise ValueError("Preserve previous probe outputs")
    gate = require_pilot_gate(
        "outputs/v11-r3-pilot-plan-01.json", "outputs/v11-r3-pilot64-final-01"
    )
    paths = [
        Path(p)
        for p in (
            "outputs/splits.json",
            "outputs/p4-training-partition-01/manifest.json",
            "outputs/v8-r-agent-heldout-150-01/manifest.json",
        )
    ]
    original, prepared, heldout = [json.loads(p.read_text()) for p in paths]
    allowed = set(training_ids(original, prepared, heldout))
    excluded = set(prepared["partitions"]["train-heldout"]) | set(heldout["ids"])
    selections = [
        Path(p)
        for p in (
            "outputs/v11-r5-feasibility-final64-input-03.json",
            "outputs/v11-r5-feasibility-final64-max-input-03.json",
        )
    ]
    selected = [read_training_pair(p) for p in selections]
    selection = selected[0][0]
    recipe = json.loads(Path(selection["report"]).read_text())
    verify_recipe(read_jsonl(selection["dataset"]), recipe, allowed, excluded)
    if [s[0]["total_tokens"] for s in selected] != [2743, 8068]:
        raise ValueError("Original complete minimum/maximum pair selection differs")
    payload = output / "payload"
    payload.mkdir(parents=True)
    rows = [s[1] for s in selected]
    (payload / "pairs.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    )
    for directory in ("scripts", "src/lifemate"):
        target = payload / directory
        target.mkdir(parents=True)
        for path in Path(directory).glob("*.py"):
            shutil.copy2(path, target / path.name)
    export = json.loads((MODEL_METADATA / "run.json").read_text())
    manifest = {
        "time": timestamp(),
        "job": job,
        "scope": "Independent last-block FP16 runtime probe; no candidate or score",
        "pilot_gate": gate["measured"],
        "allowed_sources": sorted(allowed),
        "excluded_sources": sorted(excluded),
        "selected_ids": [r["id"] for r in rows],
        "recipe_sha256": digest(selection["report"]),
        "recipe_data_sha256": digest(selection["dataset"]),
        "source_sha256": {str(p): digest(p) for p in paths + selections},
        "asr_parameters": 938008576,
        "worker_seconds": 600,
        "maximum_notebook_seconds": 900,
        "pilot_gpu_hour_budget": 2,
        "reserved_gpu_hours": 0.5,
        "requirements": dict(r.split("==") for r in [*REQUIREMENTS, "peft==0.18.1"]),
        "model": {
            "source": MODEL_SOURCE,
            "run_sha256": digest(MODEL_METADATA / "run.json"),
            "download_sha256": digest(MODEL_METADATA / "download-manifest.json"),
            "files_sha256": export["files_sha256"],
        },
        "files_sha256": {
            str(p.relative_to(payload)): digest(p)
            for p in payload.rglob("*")
            if p.is_file()
        },
    }
    atomic_json(payload / "cuda-probe.json", manifest)
    verify_bundle(payload)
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
        if any(n.endswith("/cuda-probe.json") for n in archive.getnames()):
            archive.extractall(TEMP, filter="data")
matches = {{p.parent.resolve() for root in (INPUT, TEMP) for p in root.rglob("cuda-probe.json") if sha(p) == {digest(payload / "cuda-probe.json")!r}}}
if len(matches) != 1: raise ValueError("Exact CUDA probe input missing or ambiguous")
BUNDLE = matches.pop()
sys.path[:0] = [str(BUNDLE / "src"), str(BUNDLE / "scripts")]
from r11_cuda_probe import verify_bundle
manifest = verify_bundle(BUNDLE)
prepared = {{"bundle": BUNDLE, "config": manifest}}
exports = [p for p in INPUT.rglob("run.json") if sha(p) == {manifest["model"]["run_sha256"]!r}]
if len(exports) != 1: raise ValueError("Exact main model metadata missing")
"""
    execution = """def run_stage(command, limit=None, **kwargs):
    remaining = manifest["maximum_notebook_seconds"] - (time.monotonic() - started)
    if remaining <= 0: raise TimeoutError("CUDA probe notebook budget exhausted")
    return subprocess.run(command, timeout=min(remaining, limit or remaining), check=True, **kwargs)
try:
    with (WORK / "install.log").open("x") as log:
        run_stage([sys.executable, "-m", "pip", "uninstall", "-y", "torchao", "causal-conv1d", "flash-linear-attention", "fla-core"], stdout=log, stderr=subprocess.STDOUT)
        run_stage([sys.executable, "-m", "pip", "install", *[k+"=="+v for k,v in manifest["requirements"].items()]], stdout=log, stderr=subprocess.STDOUT)
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="0,1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
               TOKENIZERS_PARALLELISM="false", PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1",
               PYTHONPATH=str(BUNDLE / "src") + ":" + str(BUNDLE / "scripts"))
    with (WORK / "probe.log").open("x") as log:
        run_stage([sys.executable, str(BUNDLE / "scripts/r11_cuda_probe.py"), "--bundle", str(BUNDLE),
                   "--input-root", str(INPUT), "--output", str(WORK / "probe")], limit=manifest["worker_seconds"], env=env, stdout=log, stderr=subprocess.STDOUT)
finally:
    (WORK / "notebook-budget.json").write_text(json.dumps({"seconds":time.monotonic()-started,"maximum_seconds":900,"gpu_count":2}))
record = json.loads((WORK / "probe/run.json").read_text())
assert record["status"] == "complete" and record["gate_pass"]
print({"status":record["status"],"gate_pass":True,"candidate_saved":False})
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
