"""CPU-only T-007 package; approval is a separate manifest-bound launch receipt."""

import argparse
import json
import shutil
import tarfile
from pathlib import Path

from kaggle_preflight import preflight, setup_cell
from prepare_cuda_latency import sanitize
from prepare_kaggle_v5_train import cell
from v13_checkpoint_pair import VERSIONS, verify_input
from v13_dfit import CONFIG
from v13_teacher import digest

from lifemate.data import load_runtime, read_jsonl
from lifemate.run_io import atomic_json


def prepare(root, job):
    if Path(job).name != job or not job.replace("-", "").isalnum():
        raise ValueError("Use a direct job ID")
    out = Path("outputs/kaggle") / job
    if out.exists():
        raise ValueError("Preserve prior package")
    source = Path("outputs/v13-eng/t007-readiness-01/download/lora-epoch")
    provenance = json.loads(
        Path("outputs/v13-eng/t007-readiness-01/provenance.json").read_text()
    )
    original = json.loads(Path("outputs/splits.json").read_text())
    if digest(root / "train/train.jsonl") != original["dataset_sha256"]:
        raise ValueError("Original data changed")
    dfit = json.loads(Path("outputs/v13-eng/t001-dfit-01/plan.json").read_text())
    heldout = json.loads(
        Path("outputs/v8-r-agent-heldout-150-01/manifest.json").read_text()
    )
    infra = json.loads(Path("outputs/v13-eng/t003-eval-01/panels.json").read_text())
    if heldout["ids"] != infra["panels"]["train-heldout"]:
        raise ValueError("Heldout differs from INF2 freeze")
    panels = {"train100": dfit["ids"], "heldout150": heldout["ids"]}
    ids = panels["train100"] + panels["heldout150"]
    payload = out / "payload"
    data = payload / "data/train"
    data.mkdir(parents=True)
    by_id = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    (data / "train.jsonl").write_text(
        "".join(
            json.dumps(sanitize(by_id[sid]), ensure_ascii=False) + "\n" for sid in ids
        )
    )
    shutil.copy2(
        root / "train/train_tools_catalog.json", data / "train_tools_catalog.json"
    )
    shutil.copytree(
        root / "train/zaic_tools",
        data / "zaic_tools",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    runtime = load_runtime(root, "train")
    initial = {}
    for sid in ids:
        target = data / "train_environment" / sid
        target.mkdir(parents=True)
        shutil.copy2(
            root / "train/train_environment" / sid / "state.json", target / "state.json"
        )
        env = runtime.ToolEnv("train", sid, root=root)
        initial[sid] = env.get_state_hash()
        if env.get_tool_calls():
            raise ValueError("Initial hash must not call tools")
    for folder in ("src/lifemate", "scripts"):
        (payload / folder).mkdir(parents=True)
        for p in Path(folder).glob("*.py"):
            shutil.copy2(p, payload / folder / p.name)
    (payload / "fewshot").mkdir()
    for name in ("manifest.json", "examples.jsonl"):
        shutil.copy2(
            Path("outputs/e5-fewshot-bank-v4-02") / name, payload / "fewshot" / name
        )
    for src, name in (
        (Path("outputs/splits.json"), "original.json"),
        (Path("configs/models.json"), "models.json"),
        (source / "run.json", "training-run.json"),
        (
            Path(
                "outputs/kaggle/v8-r-main-merge-fp16-02/results/merged-llm-fp16/run.json"
            ),
            "historical-export.json",
        ),
    ):
        shutil.copy2(src, payload / name)
    for arm in ("200", "307"):
        cp = payload / "adapters" / arm
        cp.mkdir(parents=True)
        for name, value in provenance["checks"][arm]["files_sha256"].items():
            src = source / f"checkpoint-{int(arm):06d}" / name
            if digest(src) != value:
                raise ValueError("Reviewed adapter changed")
            shutil.copy2(src, cp / name)
    atomic_json(
        payload / "config.json",
        {
            "ticket": "T-007",
            "job_id": job,
            "panels": panels,
            "versions": VERSIONS,
            "runtime": {**CONFIG, "context_limit": 16384},
            "initial_state_hashes": initial,
            "asr_parameters": 782426112,
            "training_run_sha256": provenance["training_run_sha256"],
            "adapter_sha256": {
                arm: provenance["checks"][arm]["files_sha256"] for arm in ("200", "307")
            },
            "cuda_attention": "memory-efficient",
            "cuda_prefix_cache_exact_boundary": True,
            "panel_source_sha256": {
                p: digest(p)
                for p in (
                    "outputs/v13-eng/t001-dfit-01/plan.json",
                    "outputs/v8-r-agent-heldout-150-01/manifest.json",
                    "outputs/v13-eng/t003-eval-01/panels.json",
                )
            },
        },
    )
    verify_input(payload)
    atomic_json(
        payload / "research-manifest.json",
        {
            "kind": "v13-checkpoint-pair",
            "files_sha256": {
                str(p.relative_to(payload)): digest(p)
                for p in sorted(payload.rglob("*"))
                if p.is_file()
            },
        },
    )
    upload = out / "upload"
    upload.mkdir()
    with tarfile.open(upload / "bundle.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    setup = setup_cell("checkpoint-pair", job, "\nimport os\nimport subprocess\n")
    install = cell("""with (WORK / "install.log").open("x") as log:
    subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "torchao", "flash-linear-attention", "fla-core", "causal-conv1d"], check=True, stdout=log, stderr=subprocess.STDOUT)
    requirements = [name + "==" + value for name, value in config["versions"].items()]
    subprocess.run([sys.executable, "-m", "pip", "install", *requirements, "huggingface-hub==1.10.1"], check=True, stdout=log, stderr=subprocess.STDOUT)
runtime_header(INPUT)
approvals = list(INPUT.rglob("t007-approval.json"))
if len(approvals) != 1: raise ValueError("Missing or ambiguous ARCH approval")
env = dict(os.environ, PYTHONPATH=str(BUNDLE / "src") + ":" + str(BUNDLE / "scripts"), TOKENIZERS_PARALLELISM="false", LIFEMATE_TICKET_APPROVAL=str(approvals[0]))
MODEL = TEMP / "base-model"
with (WORK / "download.log").open("x") as log:
    subprocess.run([sys.executable, str(BUNDLE / "scripts/download_cuda_models.py"), "--model", "qwen3.5-4b", "--registry", str(BUNDLE / "models.json"), "--output", str(MODEL)], check=True, env=env, stdout=log, stderr=subprocess.STDOUT)
env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
""")
    measure = cell("""for arm in ("200", "307"):
    merged = TEMP / ("merged-" + arm)
    command = [sys.executable, str(BUNDLE / "scripts/v13_checkpoint_pair.py")]
    with (WORK / ("merge-" + arm + ".log")).open("x") as log:
        subprocess.run([*command, "merge", "--bundle", str(BUNDLE), "--model", str(MODEL), "--output", str(merged), "--arm", arm], env=env, check=True, stdout=log, stderr=subprocess.STDOUT)
    shutil.copy2(merged / "run.json", WORK / ("merge-" + arm + ".json"))
    output = WORK / ("checkpoint-" + arm + ".jsonl")
    with (WORK / ("infer-" + arm + ".log")).open("x") as log:
        subprocess.run([*command, "infer", "--bundle", str(BUNDLE), "--model", str(merged), "--output", str(output), "--arm", arm], env=env, check=True, stdout=log, stderr=subprocess.STDOUT)
    state = json.loads(output.with_suffix(".run.json").read_text())
    assert state["status"] == "complete" and state["samples"] == 250
    print({"arm": arm, "status": state["status"], "samples": state["samples"]})
    # Disposable exports live only under this new run's TEMP; receipts survive.
    assert merged.parent == TEMP and merged.name == "merged-" + arm
    shutil.rmtree(merged)
with (WORK / "requirements.txt").open("x") as log:
    subprocess.run([sys.executable, "-m", "pip", "freeze"], stdout=log, check=True)
""")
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
        "cells": [setup, install, measure],
    }
    kernel = out / "kernel"
    atomic_json(kernel / "notebook.ipynb", notebook)
    atomic_json(
        kernel / "kernel-metadata.json",
        {
            "id": f"<KAGGLE_OWNER>/notebook-zaic26-{job}",
            "title": "[Notebook]ZAIC26_" + job.replace("-", "_"),
            "code_file": "notebook.ipynb",
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": True,
            "enable_internet": True,
            "dataset_sources": [f"<KAGGLE_OWNER>/dataset-zaic26-{job}"],
            "kernel_sources": [],
            "competition_sources": [],
        },
    )
    atomic_json(
        upload / "dataset-metadata.json",
        {
            "id": f"<KAGGLE_OWNER>/dataset-zaic26-{job}",
            "title": "[Dataset]ZAIC26_" + job.replace("-", "_"),
            "licenses": [{"name": "other"}],
        },
    )
    result = preflight(kernel / "notebook.ipynb", upload)
    atomic_json(out / "preflight.json", result)
    print(
        json.dumps(
            {
                "job": job,
                "samples": len(ids),
                "manifest_sha256": digest(payload / "research-manifest.json"),
                "layouts": len(result["layouts"]),
            }
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--job-id", required=True)
    a = p.parse_args()
    prepare(a.root, a.job_id)
