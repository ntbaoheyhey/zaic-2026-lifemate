"""Prepare a fresh private R3 shard; uploading and claiming are separate steps."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import tarfile
from pathlib import Path

from kaggle_preflight import preflight
from r11_expansion_protocol import require_pilot_gate
from r11_generate_cuda import RUNTIME_PROFILE, verify_bundle
from r11_rationalize import digest

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp

REQUIREMENTS = [
    "torch==2.11.0",
    "transformers==5.13.0",
    "accelerate==1.12.0",
    "safetensors==0.8.0",
    "huggingface-hub==1.10.1",
    "flash-linear-attention==0.6.0",
    "fla-core==0.6.0",
]
MODEL_SOURCE = "gianghuongtruong/notebook-zaic26-v8-r-main-merge-fp16-02/1"
MODEL_METADATA = Path("outputs/kaggle/v8-r-main-merge-fp16-02/results/merged-llm-fp16")


def cell(source, tags=()):
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {"tags": list(tags)},
        "outputs": [],
        "source": source.splitlines(keepends=True),
    }


def prepare(plan_path, part, job, root=Path("data")):
    if not re.fullmatch(r"[a-z0-9-]+", job) or part not in ("smoke", "0", "1", "2"):
        raise ValueError("Use a fresh direct job ID and smoke or shard0..2")
    output = Path("outputs/kaggle") / job
    if output.exists():
        raise ValueError("Preserve existing job artifacts")
    plan_path = Path(plan_path)
    plan = json.loads(plan_path.read_text())
    gate = require_pilot_gate(
        "outputs/v11-r3-pilot-plan-01.json", "outputs/v11-r3-pilot64-final-01"
    )
    if plan["gate_receipt"] != gate:
        raise ValueError("Expansion plan no longer matches verified pilot")
    for path, sha in {**plan["input_sha256"], **plan["files_sha256"]}.items():
        if digest(path) != sha:
            raise ValueError("Expansion plan fingerprint changed")
    all_tasks = read_jsonl(plan_path.parent / "tasks.jsonl")
    ids = plan["ids"][:2] if part == "smoke" else plan["ids"][2 + int(part) :: 3]
    selected = set(ids)
    tasks = [t for t in all_tasks if t["source_id"] in selected]
    payload = output / "payload"
    data = payload / "data/train"
    data.mkdir(parents=True)
    (payload / "tasks.jsonl").write_text(
        "".join(json.dumps(t, ensure_ascii=False) + "\n" for t in tasks)
    )
    rows = {t["source_id"]: t["sample"] for t in tasks}
    (data / "train.jsonl").write_text(
        "".join(json.dumps(rows[sid], ensure_ascii=False) + "\n" for sid in ids)
    )
    shutil.copy2(root / "train/train_tools_catalog.json", data)
    shutil.copytree(
        root / "train/zaic_tools",
        data / "zaic_tools",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
    )
    for sid in ids:
        if not re.fullmatch(r"train_[0-9]+", sid):
            raise ValueError("Unsafe source ID")
        target = data / "train_environment" / sid
        target.mkdir(parents=True)
        shutil.copy2(root / "train/train_environment" / sid / "state.json", target)
    for directory in ("src/lifemate", "scripts"):
        target = payload / directory
        target.mkdir(parents=True)
        for source in sorted(Path(directory).glob("*.py")):
            shutil.copy2(source, target / source.name)
    shutil.copytree("outputs/e5-fewshot-bank-v4-02", payload / "bank")
    shutil.copy2("outputs/splits.json", payload / "splits.json")
    export = json.loads((MODEL_METADATA / "run.json").read_text())
    model = {
        "source": MODEL_SOURCE,
        "run_sha256": digest(MODEL_METADATA / "run.json"),
        "download_sha256": digest(MODEL_METADATA / "download-manifest.json"),
        "files_sha256": export["files_sha256"],
    }
    manifest = {
        "time": timestamp(),
        "job": job,
        "part": part,
        "ids": ids,
        "tasks": len(tasks),
        "model": model,
        "requirements": REQUIREMENTS,
        "sampling": {"do_sample": True, "temperature": 0.7, "top_p": 0.9, "top_k": 0},
        "runtime_profile": RUNTIME_PROFILE,
        "timeout": 30,
        "wall_seconds": 600 if part == "smoke" else 37800,
        "plan_sha256": digest(plan_path),
        "pilot_gate": gate["measured"],
        "files_sha256": {
            str(p.relative_to(payload)): digest(p)
            for p in sorted(payload.rglob("*"))
            if p.is_file()
        },
    }
    atomic_json(payload / "generation.json", manifest)
    verify_bundle(payload)
    upload = output / "upload"
    upload.mkdir()
    with tarfile.open(upload / "bundle.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    setup = f"""import hashlib, json, os, subprocess, sys, tarfile, time
from pathlib import Path
WORK = Path.cwd()
INPUT = WORK.parent / "input"
TEMP = WORK.parent / "temp" / {job!r}
TEMP.mkdir(parents=True, exist_ok=False)
def sha(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()
for source in INPUT.rglob("*.tar.gz"):
    with tarfile.open(source) as archive:
        if any(n.endswith("/generation.json") for n in archive.getnames()):
            archive.extractall(TEMP, filter="data")
matches = {{p.parent.resolve() for root in (INPUT, TEMP)
           for p in root.rglob("generation.json")
           if sha(p) == {digest(payload / "generation.json")!r}}}
if len(matches) != 1: raise ValueError("Exact generation input missing or ambiguous")
BUNDLE = matches.pop()
sys.path[:0] = [str(BUNDLE / "src"), str(BUNDLE / "scripts")]
from r11_generate_cuda import verify_bundle
manifest, tasks, catalog = verify_bundle(BUNDLE)
prepared = {{"bundle": BUNDLE, "config": manifest}}
exports = [p for p in INPUT.rglob("run.json") if sha(p) == {model["run_sha256"]!r}]
if len(exports) != 1: raise ValueError("Exact private model export metadata missing")
print({{"setup": "passed", "sources": len(manifest["ids"]), "tasks": len(tasks)}})
"""
    install = f"""started = time.monotonic()
def run_stage(command, **kwargs):
    remaining = max(1, {manifest["wall_seconds"] + 900} - (time.monotonic() - started))
    return subprocess.run(command, timeout=remaining, check=True, **kwargs)
with (WORK / "install.log").open("x") as log:
    run_stage([sys.executable, "-m", "pip", "uninstall", "-y", "torchao", "causal-conv1d", "flash-linear-attention", "fla-core"], stdout=log, stderr=subprocess.STDOUT)
    run_stage([sys.executable, "-m", "pip", "install", *{REQUIREMENTS!r}], stdout=log, stderr=subprocess.STDOUT)
"""
    generate = """env = dict(os.environ, CUDA_VISIBLE_DEVICES="0,1", HF_HUB_OFFLINE="1",
           TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false",
           PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1",
           PYTHONPATH=str(BUNDLE / "src") + ":" + str(BUNDLE / "scripts"))
with (WORK / "generation.log").open("x") as log:
    run_stage([sys.executable, str(BUNDLE / "scripts/r11_generate_cuda.py"),
               "--bundle", str(BUNDLE), "--input-root", str(INPUT),
               "--output", str(WORK / "generation")], env=env, stdout=log, stderr=subprocess.STDOUT)
record = json.loads((WORK / "generation/run.json").read_text())
assert record["status"] == "complete" and record["completed_tasks"] == manifest["tasks"]
print({k: record[k] for k in ("status", "tasks", "completed_tasks", "elapsed_seconds")})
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
        "cells": [cell(setup, ["lifemate-preflight"]), cell(install), cell(generate)],
    }
    atomic_json(kernel / "notebook.ipynb", notebook)
    atomic_json(
        output / "preflight.json",
        preflight(kernel / "notebook.ipynb", upload, external_inputs=[MODEL_METADATA]),
    )
    return {
        "job": job,
        "sources": len(ids),
        "tasks": len(tasks),
        "layouts": 4,
        "uploaded": False,
        "model_loaded": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--plan",
        type=Path,
        default=Path("outputs/v11-r3-expansion-plan-01/manifest.json"),
    )
    parser.add_argument("--part", choices=["smoke", "0", "1", "2"], required=True)
    parser.add_argument("--job", required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.plan, args.part, args.job)))
