"""Package a CUDA ASR evaluation; model downloads and scoring remain separate."""

import argparse
import json
import shutil
import tarfile
from pathlib import Path

from asr_cuda_eval import digest, verified_requests
from kaggle_preflight import setup_cell
from prepare_kaggle_v5_train import cell
from train_asr_lora_cuda import write


def prepare(
    job_id, data, smoke=False, training_result=None, source_job=None, dataset_job=None
):
    data = Path(data)
    selection, requests = verified_requests(data)
    base = Path("outputs/kaggle") / job_id
    job = Path("kaggle/jobs") / job_id
    if base.exists() or job.exists():
        raise ValueError("Choose a new job ID; preserve prior snapshots")
    payload = base / "payload"
    payload.mkdir(parents=True)
    shutil.copytree(data, payload / "evaluation-data")
    if source_job:
        previous = Path("outputs/kaggle") / source_job / "payload"
        for name in ("scripts", "src"):
            shutil.copytree(previous / name, payload / name)
        for name in ("models.json", "requirements.txt"):
            shutil.copy2(previous / name, payload / name)
    else:
        for folder in ("scripts", "src/lifemate"):
            (payload / folder).mkdir(parents=True)
            for source in Path(folder).glob("*.py"):
                shutil.copy2(source, payload / folder / source.name)
        shutil.copy2("configs/models.json", payload / "models.json")
        (payload / "requirements.txt").write_text(
            "torch==2.11.0\ntransformers==5.13.0\npeft==0.18.1\naccelerate==1.12.0\n"
            "safetensors==0.8.0\nhuggingface-hub==1.10.1\nlibrosa==0.11.0\n"
        )
    if training_result:
        prior = Path(training_result)
        for name in ("run.json", "summary.json"):
            if json.loads((prior / name).read_text())["status"] != "complete":
                raise ValueError("Candidate requires completed training")
        target = payload / "training-result"
        target.mkdir()
        for name in ("run.json", "summary.json"):
            shutil.copy2(prior / name, target / name)
        shutil.copytree(prior / "adapter", target / "adapter")
    write(
        payload / "bundle-manifest.json",
        {
            "kind": "k5-cuda-asr-eval-v51",
            "files_sha256": {
                str(p.relative_to(payload)): digest(p)
                for p in sorted(payload.rglob("*"))
                if p.is_file()
            },
        },
    )
    upload = base / "upload"
    upload.mkdir()
    with tarfile.open(upload / "asr-eval.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    # Reuse the exact pin, hash verification and lossless ASR port from K5 training.
    training_notebook = json.loads(
        Path("kaggle/jobs/k5-asr-s5-v51-01/notebook.ipynb").read_text()
    )
    setup = setup_cell(
        "asr-eval",
        job_id,
        """
import math
import os
import subprocess
import time
""",
    )
    setup["source"] += [
        f"\nSMOKE = {smoke!r}\n",
        f"CANDIDATE = {bool(training_result)!r}\n",
    ]
    notebook = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": training_notebook["metadata"],
        "cells": [
            setup,
            training_notebook["cells"][1],
            cell("""env = dict(os.environ, CUDA_VISIBLE_DEVICES="0", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false", PYTHONPATH=str(BUNDLE / "src"))
OUTPUT = WORK / "asr-evaluation"
command = [sys.executable, str(BUNDLE / "scripts/asr_cuda_eval.py"), "infer",
           "--bundle", str(BUNDLE / "evaluation-data"), "--model", str(NATIVE),
           "--registry", str(BUNDLE / "models.json"), "--output", str(OUTPUT)]
if SMOKE:
    command += ["--smoke"]
if CANDIDATE:
    command += ["--training-result", str(BUNDLE / "training-result")]
with (WORK / "inference.log").open("x") as log:
    result = run_stage(command, env=env, stdout=log, stderr=subprocess.STDOUT, check=False)
assert result.returncode == 0, "Preserve failed output; do not retry samples"
record = json.loads((OUTPUT / "run.json").read_text())
assert record["status"] == "complete"
assert record["completed"] == (2 if SMOKE else config["sources"])
assert math.isfinite(record["peak_gib"])
print({"partition": config["partition"], "samples": record["completed"], "peak_gib": record["peak_gib"], "gpu": record["identity"]["gpu"], "dtype": record["identity"]["dtype"], "quality_scored_on_host": False})
"""),
        ],
    }
    for c in notebook["cells"]:
        compile("".join(c["source"]), "asr-eval-notebook", "exec")
    job.mkdir()
    write(job / "notebook.ipynb", notebook)
    dataset_id = f"<KAGGLE_OWNER>/dataset-zaic26-{dataset_job or job_id}"
    metadata = {
        "id": f"<KAGGLE_OWNER>/notebook-zaic26-{job_id}",
        "title": "[Notebook]ZAIC26_" + job_id.replace("-", "_"),
        "code_file": "notebook.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": True,
        "enable_internet": True,
        "dataset_sources": [dataset_id],
        "competition_sources": [],
        "kernel_sources": [],
    }
    write(job / "kernel-metadata.json", metadata)
    write(
        job / "dataset-metadata.json",
        {
            "id": dataset_id,
            "title": "[Dataset]ZAIC26_" + job_id.replace("-", "_"),
            "licenses": [{"name": "other"}],
            "description": "Audio-only original-train heldout or dev-A requests, audited source and optional trained adapter. Private only; no gold labels/transcripts.",
        },
    )
    if dataset_job:
        shutil.copy2(
            Path("kaggle/jobs") / dataset_job / "dataset-metadata.json",
            job / "dataset-metadata.json",
        )
    (job / "upload-files.txt").write_text(f"Dataset root: {upload}\nasr-eval.tar.gz\n")
    (
        job / "README.md"
    ).write_text(f"""# K5 — đánh giá ASR CUDA, {selection["partition"]}

1. Input chỉ ID/audio, cùng {len(requests)} nguồn đã khoá; gold và label chỉ dùng scorer local.
2. CPU preflight bốn bố cục trước push; smoke riêng hai nguồn tối đa 15 phút.
3. Tải ASR HF đúng revision, kiểm hash và port giữ nguyên tensor; không load model trên Mac.
4. Base/candidate dùng cùng GPU, dtype, versions, source; candidate chỉ thêm adapter đã train xong.
5. Mỗi sample nhận đủ audio lịch sử và hiện tại; không cache ASR giữa các sample.
6. Tải output, chạy asr_cuda_eval.py score trên host rồi so CER/WER/recall tên-số và P95.
7. Candidate giữ khi CER giảm, recall tên tăng, P95 tăng tối đa một giây; còn phải qua agent audio.
8. Giữ dataset/notebook private. Người dùng đã bỏ qua sharing; không dùng trình duyệt.
""")
    return {
        "job": job_id,
        "partition": selection["partition"],
        "smoke": smoke,
        "candidate": bool(training_result),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--data", required=True)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--training-result")
    parser.add_argument("--source-job")
    parser.add_argument("--dataset-job")
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(
                args.job_id,
                args.data,
                args.smoke,
                args.training_result,
                args.source_job,
                args.dataset_job,
            )
        )
    )
