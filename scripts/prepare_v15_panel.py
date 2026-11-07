"""Prepare input-only T100/H150 controls with the selected FP16 model mounted."""

import argparse
import json
import shutil
import tarfile
from pathlib import Path

from kaggle_preflight import preflight, setup_cell
from p11_mmr_quota import MMRQuotaBank
from prepare_cuda_latency import sanitize
from prepare_kaggle_v5_train import cell
from v15_panel import RUNTIME, digest, frozen_panels, verify_input

from lifemate.data import load_runtime, read_jsonl
from lifemate.run_io import atomic_json


def prepare(root, output, ident):
    if output.exists() or not ident.replace("-", "").isalnum():
        raise ValueError("Use a new output directory and simple run ID")
    panels = {k: v for k, v in frozen_panels().items() if k != "A152"}
    ids = [sid for group in panels.values() for sid in group]
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    original = json.loads(Path("outputs/splits.json").read_text())
    if digest(root / "train/train.jsonl") != original["dataset_sha256"]:
        raise ValueError("Original source data changed")
    payload = output / "payload"
    data = payload / "data/train"
    data.mkdir(parents=True)
    (data / "train.jsonl").write_text(
        "".join(
            json.dumps(sanitize(raw[sid]), ensure_ascii=False) + "\n" for sid in ids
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
            raise ValueError("Preparation called a tool")
    for folder in ["src/lifemate", "scripts"]:
        (payload / folder).mkdir(parents=True)
        for path in Path(folder).glob("*.py"):
            shutil.copy2(path, payload / folder / path.name)
    (payload / "fewshot").mkdir()
    for name in ["manifest.json", "examples.jsonl"]:
        shutil.copy2(
            Path("outputs/e5-fewshot-bank-v4-02") / name, payload / "fewshot" / name
        )
    for source, name in [
        ("outputs/splits.json", "original.json"),
        ("research/lifemate/BEST.json", "best.json"),
        (
            "outputs/kaggle/v8-r-main-merge-fp16-02/results/merged-llm-fp16/run.json",
            "model-export.json",
        ),
    ]:
        shutil.copy2(source, payload / name)
    bank = MMRQuotaBank(payload / "fewshot", payload / "original.json")
    atomic_json(
        payload / "config.json",
        {
            "id": ident,
            "panels": panels,
            "runtime": RUNTIME,
            "retrieval": "mmr_quota",
            "bank_pin": bank.pin,
            "initial_state_hashes": initial,
            "versions": {
                "torch": "2.11.0",
                "transformers": "5.13.0",
                "accelerate": "1.12.0",
                "safetensors": "0.8.0",
                "flash-linear-attention": "0.6.0",
                "fla-core": "0.6.0",
            },
        },
    )
    verify_input(payload)
    atomic_json(
        payload / "research-manifest.json",
        {
            "kind": "v15-panel",
            "files_sha256": {
                str(path.relative_to(payload)): digest(path)
                for path in sorted(payload.rglob("*"))
                if path.is_file()
            },
        },
    )
    upload = output / "upload"
    upload.mkdir()
    with tarfile.open(upload / "bundle.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    setup = setup_cell("v15-panel", ident, "\nimport os\nimport subprocess\n")
    install = cell("""with (WORK / "install.log").open("x") as log:
    subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "torchao", "flash-linear-attention", "fla-core", "causal-conv1d"], check=True, stdout=log, stderr=subprocess.STDOUT)
    subprocess.run([sys.executable, "-m", "pip", "install", *[name+"=="+version for name,version in config["versions"].items()]], check=True, stdout=log, stderr=subprocess.STDOUT)
runtime_header(INPUT)
models = [path.parent for path in INPUT.rglob("model.safetensors") if path.parent.name == "merged-llm-fp16"]
if len(models) != 1: raise ValueError("Missing or ambiguous selected checkpoint mount")
MODEL = models[0]
env = dict(os.environ, PYTHONPATH=str(BUNDLE/"src")+":"+str(BUNDLE/"scripts"), HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false", CUDA_VISIBLE_DEVICES="0")
""")
    run = cell("""for panel in ("T100", "H150"):
    output = WORK / (panel + ".jsonl")
    command = [sys.executable, str(BUNDLE/"scripts/v15_panel.py"), "infer", "--bundle", str(BUNDLE), "--model", str(MODEL), "--panel", panel, "--output", str(output)]
    with (WORK/(panel+".log")).open("x") as log:
        subprocess.run(command, check=True, env=env, stdout=log, stderr=subprocess.STDOUT)
    print({"panel":panel,"status":json.loads(output.with_suffix(".run.json").read_text())["status"]}, flush=True)
with (WORK/"requirements.txt").open("x") as log:
    subprocess.run([sys.executable,"-m","pip","freeze"],check=True,stdout=log)
""")
    kernel = output / "kernel"
    atomic_json(
        kernel / "notebook.ipynb",
        {
            "nbformat": 4,
            "nbformat_minor": 5,
            "metadata": {
                "kernelspec": {
                    "display_name": "Python 3",
                    "language": "python",
                    "name": "python3",
                }
            },
            "cells": [setup, install, run],
        },
    )
    atomic_json(
        kernel / "kernel-metadata.json",
        {
            "id": "<KAGGLE_OWNER>/notebook-zaic26-" + ident,
            "title": "[Notebook]ZAIC26_" + ident.replace("-", "_"),
            "code_file": "notebook.ipynb",
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": True,
            "enable_internet": True,
            "dataset_sources": ["<KAGGLE_OWNER>/dataset-zaic26-" + ident],
            "kernel_sources": ["<MODEL_KERNEL_SOURCE>"],
            "competition_sources": [],
        },
    )
    atomic_json(output / "preflight.json", preflight(kernel / "notebook.ipynb", upload))
    print(json.dumps({"output": str(output), "samples": len(ids), "preflight": "PASS"}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--id", required=True)
    args = parser.parse_args()
    prepare(args.root, args.output, args.id)
