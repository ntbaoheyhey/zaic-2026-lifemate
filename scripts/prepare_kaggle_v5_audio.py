"""Prepare a private paired-backend audio job without uploading any weights."""

import json
import shutil
import subprocess
import tarfile
from pathlib import Path

from cuda_latency import digest, verify_bundle
from prepare_kaggle_v5_train import cell


def main():
    job_id = "k1-e5-audio-backends-v5-02"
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
    meta = json.loads((package / "package.json").read_text())
    best = json.loads(Path("research/lifemate/BEST.json").read_text())
    if best["id"] != meta["best_id"] or best["llm"]["adapter"] is not None:
        raise ValueError("Snapshot is stale relative to BEST")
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
    dataset = root / "dataset"
    dataset.mkdir()
    with tarfile.open(dataset / "bundle.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    job = Path("kaggle/jobs") / job_id
    job.mkdir(exist_ok=True)
    slug = "lifemate-" + job_id
    cells = [
        cell(f'''import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = "0"
WORK = Path.cwd()
INPUT = WORK.parent / "input"
archives = list(INPUT.rglob("bundle.tar.gz"))
assert len(archives) == 1
TEMP = WORK.parent / "temp" / "{job_id}"
TEMP.mkdir(parents=True, exist_ok=False)
with tarfile.open(archives[0]) as archive:
    archive.extractall(TEMP, filter="data")
PAYLOAD = TEMP / "payload"
PACKAGE = PAYLOAD / "package"
DATA = PAYLOAD / "dev-a-input"
SETUP = PAYLOAD / "setup"
env = dict(os.environ, PYTHONPATH=str(PACKAGE / "src"), TOKENIZERS_PARALLELISM="false")
'''),
        cell("""subprocess.run([sys.executable, "-m", "pip", "install", "transformers==5.13.0", "accelerate==1.12.0", "huggingface-hub>=0.33"], check=True)
import torch
import transformers

assert torch.cuda.is_available()
assert tuple(map(int, torch.__version__.split("+")[0].split(".")[:2])) >= (2, 7)
print({"gpu": torch.cuda.get_device_name(0), "visible_gpus": torch.cuda.device_count(),
       "bf16": torch.cuda.is_bf16_supported(), "torch": torch.__version__,
       "cuda": torch.version.cuda, "transformers": transformers.__version__})
with (WORK / "setup.log").open("x") as log:
    subprocess.run([sys.executable, str(SETUP / "materialize_cuda_package.py"),
                    "--package", str(PACKAGE), "--cache", str(TEMP / "downloads")],
                   env=dict(env, PYTHONPATH=os.pathsep.join([str(PACKAGE / "src"), str(PACKAGE / "scripts")])),
                   stdout=log, stderr=subprocess.STDOUT, check=True)
shutil.copy2(PACKAGE / "package.json", WORK / "package.json")
"""),
        cell("""# Both arms use the same GPU, dtype, model, controller and first 20 dev-A IDs.
offline = dict(env, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
def measure(arm):
    command = [sys.executable, str(PACKAGE / "scripts/submission_entrypoint.py"),
               "--package", str(PACKAGE), "--input", str(DATA / "data"),
               "--split", "train", "--dev-a-bundle", str(DATA), "--dev-a-limit", "20",
               "--output", str(WORK / (arm + ".jsonl"))]
    with (WORK / (arm + ".log")).open("x") as log:
        result = subprocess.run(command, env=offline, stdout=log, stderr=subprocess.STDOUT, check=False)
    print({"arm": arm, "exit": result.returncode})
    assert result.returncode == 0, "Preserve failed artifacts; do not retry samples"
    summary = json.loads((WORK / (arm + ".summary.json")).read_text())
    print({k: summary.get(k) for k in ("samples", "gpu_name", "dtype", "p50_seconds", "p95_seconds", "timeouts", "execution_errors")})
    with (WORK / (arm + "-requirements.txt")).open("x") as out:
        subprocess.run([sys.executable, "-m", "pip", "freeze"], stdout=out, check=True)
    return summary

# Remove optional fast kernels in this fresh job environment to make B0 explicit.
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "flash-linear-attention", "fla-core", "causal-conv1d"], check=True)
b0 = measure("b0-torch")
subprocess.run([sys.executable, "-m", "pip", "install", "--no-build-isolation", "flash-linear-attention==0.6.0", "causal-conv1d==1.7.0"], check=True)
b1 = measure("b1-fast")
assert b0["gpu_name"] == b1["gpu_name"] and b0["dtype"] == b1["dtype"]
assert b0["torch_version"] == b1["torch_version"]
assert b0["packages"] == b1["packages"]
"""),
    ]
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
