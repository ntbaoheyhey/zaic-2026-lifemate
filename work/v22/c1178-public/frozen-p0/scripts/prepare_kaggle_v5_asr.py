"""Package the frozen original-train ASR split and native CUDA LoRA trainer."""

import argparse
import json
import shutil
import tarfile
from pathlib import Path

from kaggle_preflight import setup_cell
from prepare_kaggle_v5_train import cell
from train_asr_lora_cuda import (
    digest,
    training_epochs,
    verified_data,
    verify_resume,
    write,
)


def verified_smoke_checkpoint(prior, payload, output):
    summary = json.loads((prior / "summary.json").read_text())
    run = json.loads((prior / "run.json").read_text())
    if summary["status"] != "smoke-complete" or summary["steps"] != 5:
        raise ValueError("Resume requires the verified five-update smoke")
    provenance = run["provenance"]
    if (
        provenance["trainer_sha256"]
        != digest(payload / "scripts/train_asr_lora_cuda.py")
        or provenance["data_manifest_sha256"]
        != digest(payload / "training-data/manifest.json")
        or provenance["config"]
        != json.loads((payload / "training-config.json").read_text())
    ):
        raise ValueError("Prepared training source/data/config differs from smoke")
    checkpoint = prior / run["checkpoint"]
    verify_resume(output, provenance, checkpoint)
    return checkpoint


def prepare(
    job_id="k5-asr-lora-v5-01", data_job=None, smoke=False, resume_job=None, epochs=1
):
    training_epochs({"epochs": epochs})
    base = Path("outputs/kaggle") / job_id
    data = Path("outputs/kaggle") / (data_job or job_id) / "training-data"
    base.mkdir(exist_ok=True)
    _, manifest = verified_data(data)
    job, upload = Path("kaggle/jobs") / job_id, base / "upload"
    if job.exists() or upload.exists():
        raise ValueError("Preserve existing ASR jobs; use a fresh job ID")
    payload = base / "payload"
    payload.mkdir()
    shutil.copytree(data, payload / "training-data")
    (payload / "scripts").mkdir()
    for name in (
        "train_asr_lora_cuda.py",
        "prepare_asr_hf.py",
        "count_model_tensors.py",
        "verify_hf_snapshot.py",
        "export_completed_asr_lora.py",
    ):
        shutil.copy2(Path("scripts") / name, payload / "scripts" / name)
    (payload / "src/lifemate").mkdir(parents=True)
    for name in ("__init__.py", "data.py", "run_io.py"):
        shutil.copy2(Path("src/lifemate") / name, payload / "src/lifemate" / name)
    shutil.copy2("configs/models.json", payload / "models.json")
    write(
        payload / "training-config.json",
        {
            "rank": 8,
            "alpha": 16,
            "dropout": 0.05,
            "learning_rate": 1e-4,
            "accumulation": 8,
            "seed": 2026,
            **({"epochs": epochs} if epochs != 1 else {}),
        },
    )
    if resume_job:
        if smoke:
            raise ValueError("A resumed one-epoch job must not repeat the smoke")
        prior = Path("outputs/kaggle") / resume_job / "results/asr-lora-result"
        checkpoint = verified_smoke_checkpoint(prior, payload, base / "future-output")
        shutil.copytree(checkpoint, payload / "resume-checkpoint")
    (payload / "requirements.txt").write_text(
        "torch==2.11.0\ntransformers==5.13.0\npeft==0.18.1\naccelerate==1.12.0\n"
        "safetensors==0.8.0\nhuggingface-hub==1.10.1\nlibrosa==0.11.0\n"
    )
    write(
        payload / "bundle-manifest.json",
        {
            "kind": "k5-native-asr-lora-v5",
            "counts": manifest["counts"],
            "files_sha256": {
                str(p.relative_to(payload)): digest(p)
                for p in sorted(payload.rglob("*"))
                if p.is_file()
            },
        },
    )
    upload.mkdir()
    with tarfile.open(upload / "asr-training.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    job.mkdir()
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
        "cells": [
            setup_cell(
                "asr-train",
                job_id,
                """
import math
import os
import subprocess
import time
MODEL = TEMP / "native-asr"
""",
            ),
            cell("""runtime_header(INPUT)
started = time.monotonic()
def run_stage(command, **kwargs):
    remaining = max(1, 900 - (time.monotonic() - started)) if SMOKE else None
    return subprocess.run(command, timeout=remaining, check=kwargs.pop("check", False), **kwargs)
with (WORK / "install.log").open("x") as log:
    run_stage([sys.executable, "-m", "pip", "install", "-r", str(BUNDLE / "requirements.txt")], stdout=log, stderr=subprocess.STDOUT, check=True)
import torch
from huggingface_hub import HfApi, snapshot_download

assert torch.cuda.is_available()
runtime_header(INPUT)
sys.path[:0] = [str(BUNDLE / "scripts"), str(BUNDLE / "src")]
from prepare_asr_hf import convert
from verify_hf_snapshot import verify_snapshot

entry = json.loads((BUNDLE / "models.json").read_text())["qwen3-asr"]
ORIGINAL = TEMP / "original-asr"
NATIVE = TEMP / "native-asr"
info = HfApi().model_info(entry["base_model"], revision=entry["base_revision"], files_metadata=True)
snapshot_download(entry["base_model"], revision=entry["base_revision"], local_dir=ORIGINAL,
                  allow_patterns=["*.json", "*.safetensors", "*.txt", "*.jinja", "README.md", "LICENSE*"])
verified = verify_snapshot(ORIGINAL, info, repo_id=entry["base_model"], revision=entry["base_revision"])
(ORIGINAL / "download-manifest.json").write_text(json.dumps({
    "repo_id": entry["base_model"], "revision": entry["base_revision"], **verified}))
converted = convert(ORIGINAL, NATIVE, entry)
print({"tensor_bytes_preserved": True, "conservative_tensor_count": converted["tensor_elements_conservative"]})
with (WORK / "requirements-measured.txt").open("x") as handle:
    subprocess.run([sys.executable, "-m", "pip", "freeze"], stdout=handle, check=True)
"""),
            cell("""OUTPUT = WORK / "asr-lora-result"
env = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
       "WANDB_DISABLED": "true", "TOKENIZERS_PARALLELISM": "false",
       "PYTHONPATH": str(BUNDLE / "src"), "CUDA_VISIBLE_DEVICES": "0"}
command = [sys.executable, str(BUNDLE / "scripts/train_asr_lora_cuda.py"),
           "--data", str(BUNDLE / "training-data"), "--model", str(NATIVE),
           "--output", str(OUTPUT), "--config", str(BUNDLE / "training-config.json"),
           "--registry", str(BUNDLE / "models.json")]
if SMOKE:
    command += ["--stop-after", "5"]
if RESUME:
    command += ["--resume", str(BUNDLE / "resume-checkpoint")]
with (WORK / "training.log").open("x") as log:
    result = run_stage(command, env=env, stdout=log, stderr=subprocess.STDOUT, check=False)
if result.returncode:
    print("\\n".join((WORK / "training.log").read_text().splitlines()[-5:]))
    raise RuntimeError("K5 training failed; preserve outputs and inspect training.log")
summary = json.loads((OUTPUT / "summary.json").read_text())
assert math.isfinite(summary["peak_gib"]) and summary["peak_gib"] > 0
assert not SMOKE or summary["steps"] == 5
print({k: summary.get(k) for k in ["status", "gpu", "dtype", "steps", "best_loss", "elapsed_seconds", "peak_gib"]})
print({"quality_gate_passed": False, "next": "heldout CER/WER/slot recall then dev-A audio on CUDA"})
"""),
        ],
    }
    notebook["cells"][0]["source"].append("\nSMOKE = " + repr(smoke) + "\n")
    notebook["cells"][0]["source"].append("RESUME = " + repr(bool(resume_job)) + "\n")
    for c in notebook["cells"]:
        compile("".join(c["source"]), "K5-notebook", "exec")
    write(job / "notebook.ipynb", notebook)
    write(
        job / "kernel-metadata.json",
        {
            "id": f"<KAGGLE_OWNER>/notebook-zaic26-{job_id}",
            "title": "[Notebook]ZAIC26_" + job_id.replace("-", "_"),
            "code_file": "notebook.ipynb",
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": True,
            "enable_internet": True,
            "dataset_sources": [f"<KAGGLE_OWNER>/dataset-zaic26-{job_id}"],
            "competition_sources": [],
            "kernel_sources": [],
        },
    )
    write(
        job / "dataset-metadata.json",
        {
            "id": f"<KAGGLE_OWNER>/dataset-zaic26-{job_id}",
            "title": "[Dataset]ZAIC26_" + job_id.replace("-", "_"),
            "licenses": [{"name": "other"}],
        },
    )
    if resume_job:
        previous_metadata = json.loads(
            (Path("kaggle/jobs") / resume_job / "dataset-metadata.json").read_text()
        )
        write(job / "dataset-metadata.json", previous_metadata)
        kernel_metadata = json.loads((job / "kernel-metadata.json").read_text())
        kernel_metadata["dataset_sources"] = [previous_metadata["id"]]
        write(job / "kernel-metadata.json", kernel_metadata)
    (job / "upload-files.txt").write_text(
        f"Dataset root: {upload}\nasr-training.tar.gz\n"
    )
    (job / "README.md").write_text("""# K5 — ASR LoRA trên dữ liệu train gốc, acc5

1. Tạo dataset private từ upload-files.txt; owner chỉ điền trong metadata local.
2. Push notebook private với T4; tên notebook/dataset dưới 50 ký tự.
3. Checkpoint tải từ đúng pin configs/models.json, kiểm hash và port tensor byte-preserving trên Kaggle.
4. Chỉ 972 nguồn/3166 audio train và 108 nguồn/350 audio heldout, không dữ liệu dev hoặc validation.
5. Native Transformers 5.13.0; LoRA rank 8 trên decoder, audio encoder đóng băng; số epoch theo training-config.json, LR 1e-4.
6. Smoke riêng chỉ 5 update; loss hữu hạn, peak memory và checkpoint được giữ để resume.
7. Eval/checkpoint mỗi 50 update, early stop sau ba lần không giảm; resume cần cùng provenance và đủ optimizer/RNG.
8. Tải results về outputs/kaggle/k5-asr-lora-v5-01/results; adapter và merged ASR chỉ là ứng viên, cần CER/recall và gate audio.
9. Người dùng mở Share, thêm group Zalo AI Challenge 2026 quyền xem; không điều khiển trình duyệt.
10. Không inference/train trên Mac, không portal; giữ output cũ và một journal row cho lượt Kaggle.
""")
    return {
        "job": job_id,
        "archive_bytes": (upload / "asr-training.tar.gz").stat().st_size,
        "counts": manifest["counts"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--data-job")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--resume-job")
    parser.add_argument("--epochs", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(
                args.job_id, args.data_job, args.smoke, args.resume_job, args.epochs
            )
        )
    )
