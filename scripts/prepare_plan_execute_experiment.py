"""Prepare the private architecture comparison; no model run or upload."""

import argparse
import hashlib
import json
import re
import shutil
import tarfile
from pathlib import Path

from cuda_latency import digest, verify_bundle
from kaggle_preflight import preflight, setup_cell
from p11_mmr_quota import MMRQuotaBank
from plan_execute_experiment import (
    ARMS,
    ASR_SHA,
    DATA_SHA,
    LLM_SHA,
    PARAMETERS,
    PREFLIGHT_INDICES,
    SELECTION_SHA,
    VERSIONS,
    arm_config,
    verify_input,
)
from prepare_cuda_latency import sanitize

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json

SOURCES = [
    "gianghuongtruong/notebook-zaic26-v8-r-main-merge-fp16-02/1",
    "thanhthanh0217/notebook-zaic26-v7-b-asr2-epoch-01/1",
]


def code_cell(text):
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": text.splitlines(keepends=True),
    }


def prepare(root, original, reference, package, output, owner):
    if output.exists():
        raise ValueError("Preserve existing preparation; use a fresh directory")
    if not re.fullmatch(r"[a-z0-9_-]+", owner):
        raise ValueError("Invalid Kaggle owner slug")
    if (
        digest(reference / "bundle.json")
        != "09ec9d052eff7d9358811500180aa4f9365ed70d46210e0efdcd6f34924e0d61"
    ):
        raise ValueError("Original dev-A input bundle changed")
    reference_cfg, ids = verify_bundle(reference, audio=True)
    original_cfg = json.loads(original.read_text())
    if (
        digest(root / "train/train.jsonl") != DATA_SHA
        or original_cfg["dataset_sha256"] != DATA_SHA
        or not set(ids) <= set(original_cfg["partitions"]["dev"])
        or hashlib.sha256("\n".join(ids).encode()).hexdigest() != SELECTION_SHA
    ):
        raise ValueError("Official data or fixed dev-A membership changed")
    rows = {row["id"]: row for row in read_jsonl(root / "train/train.jsonl")}
    frozen = json.loads((package / "package.json").read_text())
    payload = output / "payload"
    data = payload / "data/train"
    data.mkdir(parents=True)
    (data / "train.jsonl").write_text(
        "".join(
            json.dumps(sanitize(rows[sid]), ensure_ascii=False) + "\n" for sid in ids
        ),
        encoding="utf-8",
    )
    shutil.copy2(
        reference / "data/train/train_tools_catalog.json",
        data / "train_tools_catalog.json",
    )
    shutil.copytree(
        reference / "data/train/zaic_tools",
        data / "zaic_tools",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copytree(
        reference / "data/train/train_environment", data / "train_environment"
    )
    bank_files = [
        "data/fewshot/manifest.json",
        "data/fewshot/examples.jsonl",
        "data/train-membership.json",
    ]
    for name in bank_files:
        if digest(package / name) != frozen["files_sha256"][name]:
            raise ValueError("Original bank bytes changed")
    shutil.copytree(package / "data/fewshot", payload / "fewshot")
    shutil.copy2(
        package / "data/train-membership.json", payload / "train-membership.json"
    )
    # Canonical LF code is what is published in Git and imported on Kaggle.
    repo = Path(__file__).resolve().parents[1]
    for folder in ("src/lifemate", "scripts"):
        (payload / folder).mkdir(parents=True)
        for source in (repo / folder).glob("*.py"):
            (payload / folder / source.name).write_text(
                source.read_text(encoding="utf-8"), encoding="utf-8", newline="\n"
            )
    # Pin the policy against the canonical uploaded source, not Windows CRLF bytes.
    bank = MMRQuotaBank(payload / "fewshot", payload / "train-membership.json")
    bank.pin["policy_source_sha256"] = digest(payload / "scripts/p11_mmr_quota.py")
    bank.pin["retrieval_source_sha256"] = digest(
        payload / "scripts/l10_dynamic_fewshot.py"
    )
    exports = frozen["merged_checkpoints"]
    config = {
        "kind": "plan-execute-gold-p1",
        "ids": ids,
        "dataset_sha256": DATA_SHA,
        "selection_sha256": SELECTION_SHA,
        "input_mode": "gold-text",
        "reference_bundle_sha256": digest(reference / "bundle.json"),
        "baseline_source_commit": "1eb199c",
        "arms": {arm: arm_config(arm) for arm in ARMS},
        "versions": VERSIONS,
        "parameters": PARAMETERS,
        "model_sha256": {"llm": LLM_SHA, "asr": ASR_SHA},
        "initial_state_hashes": reference_cfg["initial_state_hashes"],
        "preflight_indices": list(PREFLIGHT_INDICES),
        "bank_pin": bank.pin,
        "model_exports": {"llm": exports["model"], "asr": exports["asr"]},
        "model_sources": SOURCES,
        "review_required_before_full": True,
        "training": False,
        "protected_data_uploaded": False,
    }
    atomic_json(payload / "config.json", config)
    # Verify with this process's source hashes; canonical sources are independently
    # verified by the exact notebook setup in four mount layouts below.
    local_cfg = dict(config)
    local_cfg["bank_pin"] = MMRQuotaBank(
        payload / "fewshot", payload / "train-membership.json"
    ).pin
    atomic_json(payload / "config.json", local_cfg)
    verify_input(payload)
    atomic_json(payload / "config.json", config)
    atomic_json(
        payload / "research-manifest.json",
        {
            "kind": config["kind"],
            "files_sha256": {
                p.relative_to(payload).as_posix(): digest(p)
                for p in sorted(payload.rglob("*"))
                if p.is_file()
            },
        },
    )
    upload, kernel = output / "dataset", output / "kernel"
    upload.mkdir()
    kernel.mkdir()
    with tarfile.open(upload / "bundle.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    title, dataset_title = (
        "[Notebook]ZAIC26_PlanExecute_P1",
        "[Dataset]ZAIC26_PlanExecute_P1",
    )
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    dataset_slug = re.sub(r"[^a-z0-9]+", "-", dataset_title.lower()).strip("-")
    atomic_json(
        upload / "dataset-metadata.json",
        {
            "id": f"{owner}/{dataset_slug}",
            "title": dataset_title,
            "licenses": [{"name": "other"}],
            "description": "Private gold-text architecture research input. No target labels, final states or model weights. Stage review required.",
        },
    )
    setup = setup_cell(
        "plan-execute",
        "plan-execute-p1",
        '\nMODE = "preflight"\nS1_REVIEW = None  # Only a completed evidence-bound review permits full.\n',
    )
    install = code_cell("""import os
import subprocess
with (WORK / "install.log").open("x") as log:
    subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "torchao", "flash-linear-attention", "fla-core", "causal-conv1d"], check=True, stdout=log, stderr=subprocess.STDOUT)
    subprocess.run([sys.executable, "-m", "pip", "install", *[f"{k}=={v}" for k,v in config["versions"].items()]], check=True, stdout=log, stderr=subprocess.STDOUT)
""")
    execute = code_cell("""if MODE not in {"preflight", "full"}:
    raise ValueError("MODE must be preflight or full")
if MODE == "full" and S1_REVIEW is None:
    raise ValueError("Collect and review preflight before full152")
def export_directory(spec):
    matches = [p.parent for p in INPUT.rglob("run.json") if sha256_file(p) == spec["export_run_sha256"]]
    if len(matches) != 1:
        raise ValueError("Expected exactly one pinned model export")
    path = matches[0]
    for name, expected in spec["files_sha256"].items():
        if sha256_file(path / name) != expected:
            raise ValueError("Model/tokenizer artifact hash mismatch")
    return path
model = export_directory(config["model_exports"]["llm"])
asr = export_directory(config["model_exports"]["asr"])
command = [sys.executable, str(BUNDLE / "scripts/plan_execute_experiment.py"), MODE,
           "--bundle", str(BUNDLE), "--model", str(model), "--asr", str(asr),
           "--output", str(WORK / "plan-execute-results")]
if S1_REVIEW is not None:
    review = WORK / "s1-review.json"
    review.write_text(json.dumps(S1_REVIEW, ensure_ascii=False, allow_nan=False))
    command += ["--review", str(review)]
env = dict(os.environ, PYTHONPATH=str(BUNDLE / "src")+":"+str(BUNDLE / "scripts"),
           TOKENIZERS_PARALLELISM="false", HF_HUB_OFFLINE="1")
with (WORK / "experiment.log").open("x") as log:
    result = subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT)
print((WORK / "experiment.log").read_text()[-6000:])
if result.returncode:
    raise RuntimeError("Stage failed; preserve outputs and review before retry")
print("Stage finished. Independent review required; no automatic advancement.")
""")
    notebook = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {
                "name": "python3",
                "language": "python",
                "display_name": "Python 3",
            }
        },
        "cells": [setup, install, execute],
    }
    atomic_json(kernel / "notebook.ipynb", notebook)
    atomic_json(
        kernel / "kernel-metadata.json",
        {
            "id": f"{owner}/{slug}",
            "title": title,
            "code_file": "notebook.ipynb",
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": True,
            "enable_internet": True,
            "machine_shape": "NvidiaTeslaT4",
            "docker_image": "gcr.io/kaggle-private-byod/python@sha256:de153e6d303881930c51286216393d56f56b26458d0661350305a1e8144eea01",
            "docker_image_pinning_type": "original",
            "enable_tpu": False,
            "dataset_sources": [f"{owner}/{dataset_slug}"],
            "kernel_sources": SOURCES,
            "competition_sources": [],
        },
    )
    # Imported modules must be canonical as well; callers run this on an LF snapshot.
    checked = preflight(kernel / "notebook.ipynb", upload)
    atomic_json(output / "preflight4.json", checked)
    receipt = {
        "mode": "preflight",
        "status": "prepared-not-launched",
        "manifest_sha256": digest(payload / "research-manifest.json"),
        "archive_sha256": digest(upload / "bundle.tar.gz"),
        "notebook_sha256": digest(kernel / "notebook.ipynb"),
        "source_sha256": {
            p.relative_to(repo).as_posix(): digest(p)
            for folder in ("src/lifemate", "scripts")
            for p in (repo / folder).glob("*.py")
        },
        "preflight4": checked,
        "training": False,
        "model_loaded": False,
    }
    atomic_json(output / "prepared.json", receipt)
    return receipt


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "original", "reference", "package", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--owner", required=True)
    a = p.parse_args()
    result = prepare(a.root, a.original, a.reference, a.package, a.output, a.owner)
    print(
        json.dumps(
            {
                k: result[k]
                for k in ("mode", "status", "manifest_sha256", "model_loaded")
            }
        )
    )
