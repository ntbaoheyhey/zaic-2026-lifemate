"""Prepare a private paired-backend audio job without uploading any weights."""

import argparse
import copy
import json
import shutil
import subprocess
import tarfile
from pathlib import Path

from cuda_asr_handoff import asr_binding
from cuda_latency import digest, verify_bundle
from cuda_llm_handoff import llm_binding
from kaggle_preflight import setup_cell
from prepare_kaggle_v5_train import cell
from prepare_submission_package import best_config
from submission_entrypoint import runtime_config

from lifemate.fewshot import FewShotBank


def apply_best_snapshot(meta, best, bank_pin, cuda_overrides=None):
    asr_binding(best, meta)
    llm_binding(best, meta)
    if (
        best["llm"]["model_key"] != meta["model_key"]
        or best["llm"]["adapter"] is not None
        or best["asr"]["model_key"] != "qwen3-asr"
        or best["asr"]["context"] != "none"
        or best["asr"]["postprocess"] != "none"
        or best["asr"]["language"] != "Vietnamese"
        or best["asr"]["max_tokens"] != 256
        or bank_pin != meta["fewshot"]["source_pin"]
    ):
        raise ValueError("Best model/ASR/bank requires a new audited package template")
    config, _ = best_config(best)
    config.update(best["inference"])
    overrides = {} if cuda_overrides is None else cuda_overrides
    if not isinstance(overrides, dict) or set(overrides) - {
        "fewshot_token_budget",
        "max_tokens",
    }:
        raise ValueError("Only the v7 C2 CUDA inference budgets may be reduced")
    for name, value in overrides.items():
        if type(value) is not int or not 0 < value < config[name]:
            raise ValueError(
                "CUDA budget override must strictly reduce the BEST budget"
            )
    config.update(overrides)
    result = copy.deepcopy(meta)
    result.update(
        best_id=best["id"], best_commit=best["commit"], config=runtime_config(config)
    )
    if overrides:
        result["cuda_runtime_overrides"] = copy.deepcopy(overrides)
    return result


def linear_kernel_plan(mode):
    if mode not in {"fla", "fla-causal"}:
        raise ValueError("Unknown linear-attention kernel configuration")
    requirements = ["flash-linear-attention==0.6.0", "fla-core==0.6.0"]
    if mode == "fla-causal":
        requirements.append("causal-conv1d==1.7.0")
    return {
        "arm": "b1-fla" if mode == "fla" else "b1-fast",
        "requirements": requirements,
    }


def measurement_selection(samples, backends, smoke):
    if samples not in {20, 152} or backends not in {"both", "b0", "b1"}:
        raise ValueError("Use K1's 20 samples or K2's complete 152 dev-A IDs")
    return {
        "samples": 2 if smoke else samples,
        "arms": ["b0", "b1"] if backends == "both" else [backends],
    }


def measurement_entrypoint(warmup, prefix_cache):
    if prefix_cache and not warmup:
        raise ValueError("CUDA cache comparison requires the synthetic-warm control")
    if prefix_cache:
        return "cuda_cached.py"
    return "cuda_warmup.py" if warmup else "submission_entrypoint.py"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--dataset-job")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--synthetic-warmup", action="store_true")
    parser.add_argument("--cuda-prefix-cache", action="store_true")
    parser.add_argument("--samples", type=int, choices=(20, 152), default=20)
    parser.add_argument("--backends", choices=("both", "b0", "b1"), default="both")
    parser.add_argument(
        "--linear-kernels", choices=("fla", "fla-causal"), default="fla-causal"
    )
    parser.add_argument(
        "--cuda-attention", choices=("auto", "memory-efficient"), default="auto"
    )
    args = parser.parse_args()
    entrypoint = measurement_entrypoint(args.synthetic_warmup, args.cuda_prefix_cache)
    selection = measurement_selection(args.samples, args.backends, args.smoke)
    kernel_plan = linear_kernel_plan(args.linear_kernels)
    job_id = args.job_id
    if not job_id.replace("-", "").isalnum() or len(job_id) > 32:
        parser.error("Use a short alphanumeric job slug")
    root = Path("outputs/kaggle") / job_id
    if root.exists():
        raise ValueError("Preserve previous output; choose another job ID")
    payload = root / "payload"
    payload.mkdir(parents=True)
    package = payload / "package"
    old = Path("outputs/deployment-c1l3e5-v4-01")
    shutil.copytree(
        old, package, ignore=shutil.ignore_patterns("models", "__pycache__", ".cache")
    )
    for source in Path("src/lifemate").glob("*.py"):
        shutil.copy2(source, package / "src/lifemate" / source.name)
    for source in (package / "scripts").glob("*.py"):
        shutil.copy2(Path("scripts") / source.name, source)
    if args.synthetic_warmup:
        shutil.copy2("scripts/cuda_warmup.py", package / "scripts/cuda_warmup.py")
    if args.cuda_prefix_cache:
        shutil.copy2("scripts/cuda_cached.py", package / "scripts/cuda_cached.py")
    meta = json.loads((package / "package.json").read_text())
    best = json.loads(Path("research/lifemate/BEST.json").read_text())
    bank_pin = FewShotBank(best["fewshot_bank"], "outputs/splits.json").pin
    meta = apply_best_snapshot(meta, best, bank_pin)
    meta.update(
        requires_model_download=True,
        source_commit=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
    )
    meta["files_sha256"] = {
        str(p.relative_to(package)): digest(p)
        for p in package.rglob("*")
        if p.is_file() and p.name != "package.json"
    }
    (package / "package.json").write_text(json.dumps(meta, indent=2) + "\n")
    audio = Path("outputs/kaggle/deploy-c1l3e5-v4-01/dataset/dev-a-input")
    verify_bundle(audio, audio=True)
    shutil.copytree(audio, payload / "dev-a-input")
    setup = payload / "setup"
    setup.mkdir()
    for name in (
        "materialize_cuda_package.py",
        "prepare_asr_hf.py",
        "count_model_tensors.py",
        "verify_hf_snapshot.py",
    ):
        shutil.copy2(Path("scripts") / name, setup / name)
    (payload / "kaggle-manifest.json").write_text(
        json.dumps(
            {
                "kind": "cuda-audio-v51",
                "files_sha256": {
                    str(p.relative_to(payload)): digest(p)
                    for p in payload.rglob("*")
                    if p.is_file()
                },
            },
            indent=2,
        )
        + "\n"
    )
    dataset = root / "dataset"
    dataset.mkdir()
    with tarfile.open(dataset / "bundle.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    job = Path("kaggle/jobs") / job_id
    job.mkdir(exist_ok=True)
    slug = "lifemate-" + (args.dataset_job or job_id)
    cells = [
        setup_cell(
            "audio",
            job_id,
            """
import os
import subprocess
import time
os.environ["CUDA_VISIBLE_DEVICES"] = "0"
PACKAGE, DATA, SETUP = prepared["package"], prepared["data"], prepared["setup"]
env = dict(os.environ, PYTHONPATH=str(PACKAGE / "src"), TOKENIZERS_PARALLELISM="false")
""",
        ),
        cell("""runtime_header(INPUT)
smoke_started = time.monotonic()
def run_stage(command, **kwargs):
    remaining = max(1, 900 - (time.monotonic() - smoke_started)) if SMOKE else None
    return subprocess.run(command, timeout=remaining, check=kwargs.pop("check", False), **kwargs)
with (WORK / "install.log").open("x") as log:
    run_stage([sys.executable, "-m", "pip", "install", "transformers==5.13.0", "accelerate==1.12.0", "huggingface-hub==1.10.1"], stdout=log, stderr=subprocess.STDOUT, check=True)
import torch

assert torch.cuda.is_available()
assert tuple(map(int, torch.__version__.split("+")[0].split(".")[:2])) >= (2, 7)
runtime_header(INPUT)
with (WORK / "setup.log").open("x") as log:
    run_stage([sys.executable, str(SETUP / "materialize_cuda_package.py"),
                    "--package", str(PACKAGE), "--cache", str(TEMP / "downloads")],
                   env=dict(env, PYTHONPATH=os.pathsep.join([str(PACKAGE / "src"), str(PACKAGE / "scripts")])),
                   stdout=log, stderr=subprocess.STDOUT, check=True)
shutil.copy2(PACKAGE / "package.json", WORK / "package.json")
"""),
        cell("""# Both arms use the same GPU, dtype, model, controller and first 20 dev-A IDs.
offline = dict(env, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
def measure(arm):
    command = [sys.executable, str(PACKAGE / "scripts" / ENTRYPOINT),
               "--package", str(PACKAGE), "--input", str(DATA / "data"),
               "--split", "train", "--dev-a-bundle", str(DATA), "--dev-a-limit", str(SAMPLES),
               "--output", str(WORK / (arm + ".jsonl")), "--cuda-attention", CUDA_ATTENTION]
    with (WORK / (arm + ".log")).open("x") as log:
        result = run_stage(command, env=offline, stdout=log, stderr=subprocess.STDOUT, check=False)
    print({"arm": arm, "exit": result.returncode})
    assert result.returncode == 0, "Preserve failed artifacts; do not retry samples"
    summary = json.loads((WORK / (arm + ".summary.json")).read_text())
    print({k: summary.get(k) for k in ("samples", "gpu_name", "dtype", "p50_seconds", "p95_seconds", "timeouts", "execution_errors", "cuda_peak_allocated_gib", "cuda_peak_observed_gib", "cuda_peak_observed_samples")})
    assert summary["execution_errors"] == 0
    assert summary["samples"] == SAMPLES
    assert summary["cuda_peak_observed_gib"] is not None
    assert all(__import__("math").isfinite(summary[k]) for k in ("p50_seconds", "p95_seconds", "cuda_peak_observed_gib"))
    with (WORK / (arm + "-requirements.txt")).open("x") as out:
        subprocess.run([sys.executable, "-m", "pip", "freeze"], stdout=out, check=True)
    return summary

# Remove optional fast kernels in this fresh job environment to make B0 explicit.
with (WORK / "b0-install.log").open("x") as log:
    run_stage([sys.executable, "-m", "pip", "uninstall", "-y", "flash-linear-attention", "fla-core", "causal-conv1d"], stdout=log, stderr=subprocess.STDOUT, check=True)
if "b0" in ARMS:
    b0 = measure("b0-torch")
if "b1" in ARMS:
    with (WORK / "b1-install.log").open("x") as log:
        binary = ["--only-binary=:all:"] if LINEAR_KERNELS == "fla" else ["--no-build-isolation"]
        run_stage([sys.executable, "-m", "pip", "install", *binary, *FAST_REQUIREMENTS], stdout=log, stderr=subprocess.STDOUT, check=True)
        check = "from transformers.models.qwen3_5 import modeling_qwen3_5 as m; assert m.chunk_gated_delta_rule is not None and m.fused_recurrent_gated_delta_rule is not None; print({'chunk':m.chunk_gated_delta_rule.__module__, 'recurrent':m.fused_recurrent_gated_delta_rule.__module__, 'compiled_causal_conv':m.causal_conv1d_fn is not None})"
        if LINEAR_KERNELS == "fla":
            check += "; assert m.causal_conv1d_fn is None"
        run_stage([sys.executable, "-c", check], env=offline, stdout=log, stderr=subprocess.STDOUT, check=True)
    b1 = measure(FAST_ARM)
if len(ARMS) == 2:
    assert b0["gpu_name"] == b1["gpu_name"] and b0["dtype"] == b1["dtype"]
    assert b0["torch_version"] == b1["torch_version"]
    assert b0["packages"] == b1["packages"]
"""),
    ]
    cells[0]["source"].append("\nSMOKE = " + repr(args.smoke) + "\n")
    cells[0]["source"].append("ENTRYPOINT = " + repr(entrypoint) + "\n")
    cells[0]["source"].append("SAMPLES = " + repr(selection["samples"]) + "\n")
    cells[0]["source"].append("ARMS = " + repr(selection["arms"]) + "\n")
    cells[0]["source"].append("CUDA_ATTENTION = " + repr(args.cuda_attention) + "\n")
    cells[0]["source"].append("LINEAR_KERNELS = " + repr(args.linear_kernels) + "\n")
    cells[0]["source"].append(
        "FAST_REQUIREMENTS = " + repr(kernel_plan["requirements"]) + "\n"
    )
    cells[0]["source"].append("FAST_ARM = " + repr(kernel_plan["arm"]) + "\n")
    notebook = {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            }
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    for c in cells:
        compile("".join(c["source"]), "notebook", "exec")
    (job / "notebook.ipynb").write_text(json.dumps(notebook, indent=1) + "\n")
    metadata = {
        "id": f"<KAGGLE_OWNER>/notebook-zaic26-{job_id}",
        "title": "[Notebook]ZAIC26_" + job_id.replace("-", "_"),
        "code_file": "notebook.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": True,
        "enable_internet": True,
        "dataset_sources": [f"<KAGGLE_OWNER>/{slug}"],
        "competition_sources": [],
        "kernel_sources": [],
    }
    (job / "kernel-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    (job / "dataset-metadata.json").write_text(
        json.dumps(
            {
                "id": f"<KAGGLE_OWNER>/{slug}",
                "title": "[Dataset]ZAIC26_" + job_id.replace("-", "_"),
                "licenses": [{"name": "other"}],
                "description": "Audited dev-A audio inputs and train-only demonstrations. No weights or gold dev transcripts. Private only.",
            },
            indent=2,
        )
        + "\n"
    )
    (job / "upload-files.txt").write_text(f"Dataset root: {dataset}\nbundle.tar.gz\n")
    if args.dataset_job:
        shutil.copy2(
            Path("kaggle/jobs") / args.dataset_job / "dataset-metadata.json",
            job / "dataset-metadata.json",
        )
    (job / "README.md").write_text(
        f"# K1 audio B0/B1 — {job_id}\n\n"
        f"1. Version dataset private hiện có bằng `{dataset}`; giữ version cũ và quyền nhóm.\n"
        "2. Điền OWNER vào metadata local, push notebook mới trên acc1 với T4x2; không chi tiền.\n"
        "3. Setup nhận archive hoặc payload đã giải nén; từ chối nhiều gói input.\n"
        "4. Tải checkpoint HF đúng pin và kiểm hash; không upload weights Mac.\n"
        "5. T4 dùng FP16 theo compute capability; cả hai nhánh dùng cùng GPU0 và 20 ID audio.\n"
        f"6. Backend B1 là {kernel_plan['arm']}: {args.linear_kernels}; FLA 0.6.0, convolution Torch fallback khi chọn fla.\n"
        f"7. Tải output về `outputs/kaggle/{job_id}/results/`, chấm local; giữ log khi lỗi.\n"
        "8. Chưa coi smoke/parity là quality gate; cần K2 audio đủ 152 ID trước chọn bundle.\n"
    )
    print(
        json.dumps(
            {
                "job": job_id,
                "archive_bytes": (dataset / "bundle.tar.gz").stat().st_size,
                "model_files_uploaded": 0,
            }
        )
    )


if __name__ == "__main__":
    main()
