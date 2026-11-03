"""Prepare the second T4 OOM rung and a separate five-update GPU smoke."""

import argparse
import json
import shutil
from pathlib import Path

from kaggle_inputs import sha256_file
from kaggle_preflight import setup_cell
from prepare_kaggle_v5_train import cell
from train_lora_cuda import verify_bundle, write


def prepare(job_id, nf4=False):
    source = Path("outputs/kaggle/k3-e5-lr1e4-v5-03/upload")
    base = Path("outputs/kaggle") / job_id
    job = Path("kaggle/jobs") / job_id
    if base.exists() or job.exists():
        raise ValueError("Use a fresh job ID; preserve previous outputs")
    base.mkdir()
    dataset = base / "dataset"
    shutil.copytree(
        source, dataset, ignore=shutil.ignore_patterns("dataset-metadata.json")
    )
    for name in ("train_lora_cuda.py", "completion_dataset.py"):
        shutil.copy2(Path("scripts") / name, dataset / name)
    shutil.copy2("configs/models.json", dataset / "models.json")
    config = json.loads((dataset / "config.json").read_text())
    config["max_seq_length"] = 6144
    if nf4:
        prior = json.loads(
            Path(
                "outputs/kaggle/k3-e5-s5-v51-02/results/lora-smoke/run.json"
            ).read_text()
        )
        summary = json.loads(
            Path(
                "outputs/kaggle/k3-e5-s5-v51-02/results/lora-smoke/summary.json"
            ).read_text()
        )
        if summary.get("error_type") != "OutOfMemoryError":
            raise ValueError("NF4 rung requires observed cap6144 OOM")
        config.update(
            base_quantization="nf4",
            bitsandbytes_version="0.50.2",
            expected_base_parameters=prior["base_parameters"],
        )
        with (dataset / "requirements.txt").open("a") as handle:
            handle.write("bitsandbytes==0.50.2\n")
    write(dataset / "config.json", config)
    manifest = json.loads((dataset / "manifest.json").read_text())
    manifest["files_sha256"] = {
        p.name: sha256_file(p)
        for p in dataset.iterdir()
        if p.is_file() and p.name != "manifest.json"
    }
    write(dataset / "manifest.json", manifest)
    verify_bundle(dataset)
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
                "llm-train",
                job_id,
                """
import math
import os
import subprocess
import time
MODEL = TEMP / "hf-model"
OUTPUT = WORK / "lora-smoke"
""",
            ),
            cell("""runtime_header(INPUT)
started = time.monotonic()
def run_stage(command, **kwargs):
    remaining = max(1, 900 - (time.monotonic() - started))
    return subprocess.run(command, timeout=remaining, check=kwargs.pop("check", False), **kwargs)
with (WORK / "install.log").open("x") as log:
    run_stage([sys.executable, "-m", "pip", "install", "-r", str(BUNDLE / "requirements.txt")], stdout=log, stderr=subprocess.STDOUT, check=True)
runtime_header(INPUT)
from huggingface_hub import HfApi, snapshot_download
from verify_hf_snapshot import verify_snapshot
info = HfApi().model_info(config["model"]["repo_id"], revision=config["model"]["revision"], files_metadata=True)
snapshot_download(config["model"]["repo_id"], revision=config["model"]["revision"], local_dir=MODEL,
                  allow_patterns=["*.json", "*.safetensors", "*.txt", "*.jinja", "README.md", "LICENSE*"])
verified = verify_snapshot(MODEL, info, repo_id=config["model"]["repo_id"], revision=config["model"]["revision"])
(MODEL / "download-manifest.json").write_text(json.dumps({**config["model"], **verified}))
"""),
            cell("""env = dict(os.environ, CUDA_VISIBLE_DEVICES="0,1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
command = [sys.executable, str(BUNDLE / "train_lora_cuda.py"), "--bundle", str(BUNDLE),
           "--model", str(MODEL), "--output", str(OUTPUT), "--stop-after", "5"]
with (WORK / "smoke.log").open("x") as log:
    result = run_stage(command, cwd=BUNDLE, env=env, stdout=log, stderr=subprocess.STDOUT, check=False)
assert result.returncode == 0, "Failed smoke; keep checkpoint/logs and do not start full training"
summary = json.loads((OUTPUT / "summary.json").read_text())
assert summary["progress"]["optimizer_updates"] == 5
updates = [json.loads(line) for line in (OUTPUT / "updates.jsonl").read_text().splitlines()]
assert updates and all(math.isfinite(u["loss"]) for u in updates)
assert math.isfinite(summary["peak_memory_gib"])
print({k: summary[k] for k in ("gpu", "dtype", "gpu_count_used", "training_seconds", "peak_memory_gib", "length_filter")})
print({"smoke_updates": 5, "full_training_started": False, "next": "resume to smoke50 on acc2; acc3 remains blocked"})
"""),
        ],
    }
    for c in notebook["cells"]:
        compile("".join(c["source"]), "K3-smoke", "exec")
    write(job / "notebook.ipynb", notebook)
    previous = Path("kaggle/jobs/k3-e5-lr1e4-v5-03")
    meta = json.loads((previous / "kernel-metadata.json").read_text())
    meta.update(
        id=f"<KAGGLE_OWNER>/notebook-zaic26-{job_id}",
        title="[Notebook]ZAIC26_" + job_id.replace("-", "_"),
    )
    write(job / "kernel-metadata.json", meta)
    shutil.copy2(previous / "dataset-metadata.json", job / "dataset-metadata.json")
    (job / "upload-files.txt").write_text(
        f"Dataset root: {dataset}\nAll files except local dataset-metadata.json\n"
    )
    (job / "README.md").write_text("""# K3 bậc 2 — smoke 5 update

1. Chỉ acc2 LR 1e-4; cap 6144, bỏ nguyên ví dụ dài, không cắt target.
2. FP16/hai T4/checkpointing/LoRA FP32/GradScaler giữ như bậc 1.
3. Chạy CPU preflight đủ bốn bố cục; lỗi thì không push.
4. Version dataset private, kiểm status và quota trước push notebook mới.
5. Smoke 5 optimizer update, số loss hữu hạn và peak memory; không train full ở notebook này.
6. Khi qua, tải checkpoint để resume 50 update trên acc2; acc3 tiếp tục chờ.
7. Mở Share, thêm group Zalo AI Challenge 2026 (quyền xem), giữ private.
""")
    if nf4:
        text = (job / "README.md").read_text().replace("bậc 2", "bậc 3 — NF4")
        text = text.replace(
            "2. FP16/hai T4/checkpointing/LoRA FP32/GradScaler giữ như bậc 1.",
            "2. Base NF4 bằng bitsandbytes 0.50.2, compute FP16; hai T4/checkpointing/LoRA FP32/GradScaler giữ nguyên.",
        ).replace(
            "7. Mở Share, thêm group Zalo AI Challenge 2026 (quyền xem), giữ private.",
            "7. K4 phải eval adapter trên base FP16/bf16; không dùng NF4 làm số chất lượng nộp. Sharing deferred, giữ private.",
        )
        (job / "README.md").write_text(text)
    print(json.dumps({"job": job_id, "max_seq_length": 6144, "smoke_updates": 5}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--nf4", action="store_true")
    args = parser.parse_args()
    prepare(args.job_id, args.nf4)
