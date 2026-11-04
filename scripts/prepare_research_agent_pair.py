"""Stage independent gold heldout inputs and a verified fast adapter, no model run."""

import argparse
import json
import shutil
import tarfile
from pathlib import Path

from cuda_latency import digest
from export_selected_llm_lora import selected_checkpoint
from kaggle_preflight import preflight, setup_cell
from prepare_cuda_latency import sanitize
from prepare_kaggle_v5_train import cell
from prepare_research_holdout import select_ids
from research_agent_pair import verify_input

from lifemate.data import load_runtime, read_jsonl
from lifemate.run_io import atomic_json


def prepare(job, root, heldout, smoke):
    if Path(job).name != job or not job.replace("-", "").isalnum():
        raise ValueError("Use a direct fresh job ID")
    output, tracked = Path("outputs/kaggle") / job, Path("kaggle/jobs") / job
    if output.exists() or tracked.exists():
        raise ValueError("Preserve existing job inputs")
    frozen = json.loads(heldout.read_text())
    original = json.loads(Path("outputs/splits.json").read_text())
    if (
        frozen["original_manifest_sha256"] != digest("outputs/splits.json")
        or digest(root / "train/train.jsonl") != original["dataset_sha256"]
    ):
        raise ValueError("Frozen source data differs")
    for name, expected in frozen["exposure_sha256"].items():
        if digest(name) != expected:
            raise ValueError("Training/few-shot exposure changed")
    exposure = list(frozen["exposure_sha256"])
    excluded = {r["source_id"] for name in exposure[:2] for r in read_jsonl(name)}
    excluded.update(r["id"] for r in read_jsonl(exposure[2]))
    rows = read_jsonl(root / "train/train.jsonl")
    selected, _ = select_ids(original["partitions"]["train"], rows, excluded)
    if selected != frozen["ids"]:
        raise ValueError("Heldout differs from independent fixed selection")
    source = Path("outputs/kaggle/v6-ft-fast-epoch-01")
    _record, checkpoint, hashes = selected_checkpoint(
        source / "results/lora-epoch", source / "dataset"
    )
    hashes = {
        name: hashes[name]
        for name in (
            "adapter_config.json",
            "adapter_model.safetensors",
            "progress.json",
        )
    }
    payload = output / "payload"
    data = payload / "data/train"
    data.mkdir(parents=True)
    by_id = {r["id"]: r for r in rows}
    (data / "train.jsonl").write_text(
        "".join(
            json.dumps(sanitize(by_id[sid]), ensure_ascii=False) + "\n"
            for sid in selected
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
    for sid in selected:
        target = data / "train_environment" / sid
        target.mkdir(parents=True)
        shutil.copy2(
            root / "train/train_environment" / sid / "state.json", target / "state.json"
        )
        env = runtime.ToolEnv("train", sid, root=root)
        initial[sid] = env.get_state_hash()
        if env.get_tool_calls():
            raise ValueError("Initial-state audit cannot execute calls")
    control = Path("outputs/kaggle/v7-c-asr2-a152-01/payload/package")
    control_meta = json.loads((control / "package.json").read_text())
    for folder in ("scripts", "src/lifemate"):
        (payload / folder).mkdir(parents=True)
        for path in Path(folder).glob("*.py"):
            shutil.copy2(path, payload / folder / path.name)
    # Preserve the actual BEST controller/EOS/cache implementation for this audit.
    for path in (control / "src/lifemate").glob("*.py"):
        relative = str(path.relative_to(control))
        if digest(path) != control_meta["files_sha256"][relative]:
            raise ValueError("Frozen BEST runtime source differs")
        shutil.copy2(path, payload / relative)
    relative = "scripts/submission_runtime.py"
    if digest(control / relative) != control_meta["files_sha256"][relative]:
        raise ValueError("Frozen BEST watchdog differs")
    shutil.copy2(control / relative, payload / relative)
    (payload / "fewshot").mkdir()
    for name in ("manifest.json", "examples.jsonl"):
        shutil.copy2(
            Path("outputs/e5-fewshot-bank-v4-02") / name, payload / "fewshot" / name
        )
    shutil.copy2(heldout, payload / "heldout.json")
    shutil.copy2("outputs/splits.json", payload / "original.json")
    shutil.copy2("configs/models.json", payload / "models.json")
    shutil.copy2(source / "results/lora-epoch/run.json", payload / "training-run.json")
    (payload / "adapter").mkdir()
    for name in hashes:
        shutil.copy2(checkpoint / name, payload / "adapter" / name)
    best = json.loads(Path("outputs/BEST.json").read_text())
    if best["flags"] != [
        "--block-repeated-calls",
        "--fewshot-token-budget",
        "2048",
        "--min-generation-seconds",
        "3",
    ]:
        raise ValueError("BEST prompt options changed; audit before preparing")
    atomic_json(
        payload / "config.json",
        {
            "job_id": job,
            "partition": "train-heldout-agent",
            "adapter_sha256": hashes,
            "checkpoint": checkpoint.name,
            "training_run_sha256": digest(payload / "training-run.json"),
            "control_package_sha256": digest(control / "package.json"),
            "control_source_commit": control_meta["source_commit"],
            "initial_state_hashes": initial,
            "runtime": control_meta["config"],
            "notes": "Gold paired prompt-only audit; both arms use fast selected adapter. No dev-A selection. Training included E5; fewshot0 is an ablation. GPU timing is diagnostic, not A30 evidence.",
        },
    )
    verify_input(payload)
    atomic_json(
        payload / "research-manifest.json",
        {
            "kind": "v8-research-agent-pair",
            "files_sha256": {
                str(p.relative_to(payload)): digest(p)
                for p in sorted(payload.rglob("*"))
                if p.is_file()
            },
        },
    )
    upload = output / "upload"
    upload.mkdir()
    with tarfile.open(upload / "bundle.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    setup = setup_cell(
        "research-agent",
        job,
        f"\nimport os\nimport subprocess\nimport time\nSMOKE = {smoke!r}\n",
    )
    install = cell("""started = time.monotonic()
def run_stage(command, **kwargs):
    remaining = max(1, (900 if SMOKE else 14400) - (time.monotonic() - started))
    return subprocess.run(command, timeout=remaining, check=kwargs.pop("check", True), **kwargs)
with (WORK / "install.log").open("x") as log:
    run_stage([sys.executable, "-m", "pip", "uninstall", "-y", "torchao", "flash-linear-attention", "fla-core", "causal-conv1d"], stdout=log, stderr=subprocess.STDOUT)
    run_stage([sys.executable, "-m", "pip", "install", "torch==2.11.0", "transformers==5.13.0", "peft==0.21.2", "accelerate==1.12.0", "safetensors==0.8.0", "huggingface-hub==1.10.1", "flash-linear-attention==0.6.0", "fla-core==0.6.0"], stdout=log, stderr=subprocess.STDOUT)
runtime_header(INPUT)
MODEL = TEMP / "model"
env = dict(os.environ, PYTHONPATH=str(BUNDLE / "src") + ":" + str(BUNDLE / "scripts"), TOKENIZERS_PARALLELISM="false")
with (WORK / "download.log").open("x") as log:
    run_stage([sys.executable, str(BUNDLE / "scripts/download_cuda_models.py"), "--model", "qwen3.5-4b", "--registry", str(BUNDLE / "models.json"), "--output", str(MODEL)], env=env, stdout=log, stderr=subprocess.STDOUT)
""")
    measure = cell("""env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
command = [sys.executable, str(BUNDLE / "scripts/research_agent_pair.py"), "--bundle", str(BUNDLE), "--model", str(MODEL), "--output", str(WORK / "agent-pair")]
if SMOKE: command.append("--smoke")
with (WORK / "inference.log").open("x") as log:
    run_stage(command, env=env, stdout=log, stderr=subprocess.STDOUT)
record = json.loads((WORK / "agent-pair/run.json").read_text())
assert record["status"] == "complete" and record["samples"] == (2 if SMOKE else 150)
print({k: record[k] for k in ("status", "samples", "completed_arms")})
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
    tracked.mkdir(parents=True)
    atomic_json(tracked / "notebook.ipynb", notebook)
    atomic_json(
        tracked / "kernel-metadata.json",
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
        tracked / "dataset-metadata.json",
        {
            "id": f"<KAGGLE_OWNER>/dataset-zaic26-{job}",
            "title": "[Dataset]ZAIC26_" + job.replace("-", "_"),
            "licenses": [{"name": "other"}],
        },
    )
    shutil.copytree(tracked, output / "kernel")
    report = preflight(output / "kernel/notebook.ipynb", upload)
    atomic_json(output / "preflight.json", report)
    return {
        "job": job,
        "samples": 2 if smoke else 150,
        "arms": 2,
        "preflight_layouts": len(report["layouts"]),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--job-id", required=True)
    p.add_argument("--root", type=Path, default=Path("data"))
    p.add_argument(
        "--heldout",
        type=Path,
        default=Path("outputs/v8-r-agent-heldout-150-01/manifest.json"),
    )
    p.add_argument("--smoke", action="store_true")
    a = p.parse_args()
    print(json.dumps(prepare(a.job_id, a.root, a.heldout, a.smoke)))
