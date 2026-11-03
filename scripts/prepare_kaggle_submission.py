"""Freeze BEST into a private Kaggle job; no model inference runs on the Mac."""

import argparse
import json
import shutil
import subprocess
import tarfile
from pathlib import Path

from cuda_latency import digest, verify_bundle
from prepare_submission_package import best_config, checkpoint_spec, portable_bank
from submission_entrypoint import verify_package


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--owner", required=True)
    parser.add_argument("--public-dataset", required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--smoke-bundle", type=Path, required=True)
    args = parser.parse_args()
    if not args.job_id.replace("-", "").isalnum():
        raise ValueError("Invalid job identifier")
    output = Path("outputs/kaggle") / args.job_id
    output.mkdir(parents=True, exist_ok=False)
    payload = output / "payload"
    package = payload / "package"
    package.mkdir(parents=True)
    best = json.loads(Path("research/lifemate/BEST.json").read_text())
    if best["llm"]["adapter"] is not None:
        raise ValueError("This builder packages the current pretrained BEST only")
    config, _ = best_config(best)
    bank = portable_bank(best["fewshot_bank"], "outputs/splits.json", package)
    shutil.copytree(
        "src/lifemate",
        package / "src/lifemate",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    (package / "scripts").mkdir()
    for name in (
        "submission_entrypoint.py",
        "submission_runtime.py",
        "cuda_audio.py",
        "cuda_latency.py",
        "count_model_tensors.py",
        "submission_format.py",
        "validate_submission.py",
        "kaggle_submission_entrypoint.py",
    ):
        shutil.copy2(Path("scripts") / name, package / "scripts" / name)
    (package / "configs").mkdir()
    shutil.copy2("configs/models.json", package / "configs/models.json")
    registry = json.loads(Path("configs/models.json").read_text())
    model, asr = (
        checkpoint_spec(registry[best["llm"]["model_key"]]),
        checkpoint_spec(registry[best["asr"]["model_key"]]),
    )
    meta = {
        "best_id": best["id"],
        "model_key": best["llm"]["model_key"],
        "model": model,
        "asr": asr,
        "config": config,
        "fewshot": bank,
        "model_directory": "models/llm",
        "asr_directory": "models/asr",
        "requires_model_download": True,
        "cuda_verified": False,
        "synthetic_warmup": {"repetitions": [64, 1024], "max_new_tokens": 2},
        "source_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "source_best_sha256": digest(Path("research/lifemate/BEST.json")),
        "files_sha256": {
            str(p.relative_to(package)): digest(p)
            for p in package.rglob("*")
            if p.is_file()
        },
    }
    write_json(package / "package.json", meta)
    verify_package(package)
    verify_bundle(args.smoke_bundle, audio=True)
    shutil.copytree(args.smoke_bundle, payload / "dev-a-input")
    (payload / "setup").mkdir()
    for name in (
        "materialize_cuda_package.py",
        "prepare_asr_hf.py",
        "verify_hf_snapshot.py",
        "count_model_tensors.py",
    ):
        shutil.copy2(Path("scripts") / name, payload / "setup" / name)
    public = args.root / "public_test/public_test.jsonl"
    write_json(
        payload / "bundle.json",
        {
            "best_id": best["id"],
            "public_input_sha256": digest(public),
            "public_samples": sum(1 for _ in public.open()),
            "files_sha256": {
                str(p.relative_to(payload)): digest(p)
                for p in payload.rglob("*")
                if p.is_file() and "__pycache__" not in p.parts
            },
        },
    )
    dataset = output / "dataset"
    dataset.mkdir()
    with tarfile.open(dataset / "submission-bundle.tar.gz", "w:gz") as archive:
        archive.add(
            payload,
            arcname="payload",
            filter=lambda info: (
                None if "__pycache__" in Path(info.name).parts else info
            ),
        )
    shutil.copy2(
        "scripts/kaggle_submission_job.py", dataset / "kaggle_submission_job.py"
    )
    dataset_id = args.owner + "/lifemate-" + args.job_id
    write_json(
        dataset / "dataset-metadata.json",
        {
            "id": dataset_id,
            "title": "LifeMate " + args.job_id,
            "licenses": [{"name": "other"}],
        },
    )
    kernel = output / "kernel"
    kernel.mkdir()
    script_hash = digest(dataset / "kaggle_submission_job.py")
    archive_hash = digest(dataset / "submission-bundle.tar.gz")
    source = f"""import hashlib, subprocess, sys
from pathlib import Path
work = Path.cwd()
root = work.parent / "input"
scripts = list(root.rglob("kaggle_submission_job.py"))
archives = list(root.rglob("submission-bundle.tar.gz"))
assert len(scripts) == len(archives) == 1, "Expected one frozen bundle"
assert hashlib.sha256(scripts[0].read_bytes()).hexdigest() == {script_hash!r}
assert hashlib.sha256(archives[0].read_bytes()).hexdigest() == {archive_hash!r}
subprocess.run([sys.executable, str(scripts[0]), "--archive", str(archives[0]),
                "--input-root", str(root), "--work", str(work)], check=True)
"""
    write_json(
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
            "cells": [
                {
                    "cell_type": "code",
                    "execution_count": None,
                    "metadata": {},
                    "outputs": [],
                    "source": source.splitlines(keepends=True),
                }
            ],
        },
    )
    write_json(
        kernel / "kernel-metadata.json",
        {
            "id": args.owner + "/notebook-zaic26-" + args.job_id,
            "title": "LifeMate BEST submission " + args.job_id,
            "code_file": "notebook.ipynb",
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": True,
            "enable_internet": True,
            "dataset_sources": [dataset_id, args.public_dataset],
            "kernel_sources": [],
            "competition_sources": [],
        },
    )
    write_json(
        output / "run.json",
        {
            "id": args.job_id,
            "status": "prepared",
            "platform": "kaggle",
            "best_id": best["id"],
            "source_commit": meta["source_commit"],
            "archive_sha256": archive_hash,
            "runner_sha256": script_hash,
            "notebook_sha256": digest(kernel / "notebook.ipynb"),
            "package_sha256": digest(package / "package.json"),
            "public_inference_on_mac": False,
            "portal_submission_performed": False,
        },
    )
    print(json.dumps({"output": str(output), "best": best["id"], "prepared": True}))


if __name__ == "__main__":
    main()
