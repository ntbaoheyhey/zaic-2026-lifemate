"""Build a private, code-only probe; MODE changes stages, never training."""

import argparse
import json
import shutil
import tarfile
from pathlib import Path

from lifemate.gipformer_runtime import digest
from lifemate.run_io import atomic_json


def prepare(output, support, evidence, owner):
    root = Path(__file__).resolve().parents[1]
    output, support, evidence = Path(output), Path(support), Path(evidence)
    output.mkdir(parents=True, exist_ok=False)
    upload, dataset, kernel = output / "dataset", output / "payload", output / "kernel"
    upload.mkdir()
    dataset.mkdir()
    kernel.mkdir()
    title = "[Notebook]ZAIC26_Gipformer_Runtime_G0"
    dataset_title = "[Dataset]ZAIC26_Gipformer_Runtime_G0"
    if max(len(title), len(dataset_title)) > 50:
        raise ValueError("Kaggle title too long")
    names = [
        "src/lifemate/__init__.py",
        "src/lifemate/run_io.py",
        "src/lifemate/gipformer_runtime.py",
        "src/lifemate/gipformer_asr.py",
        "src/lifemate/gipformer_worker.py",
        "scripts/gipformer_runtime_probe.py",
        "scripts/gipformer_probe_bootstrap.py",
    ]
    for name in names:
        target = dataset / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / name, target)
    support_manifest = json.loads((support / "asr-comparison-package.json").read_text())
    for name in ("icefall-source.tgz.bin", "gipformer-wheels.json"):
        if digest(support / name) != support_manifest["files_sha256"][name]:
            raise ValueError("Audited native dependency package changed")
        shutil.copy2(support / name, dataset / name)
    atomic_json(
        dataset / "probe-pins.json",
        {
            "runtime_manifest_sha256": digest(
                evidence / "best-runtime/ASR_RUNTIME.json"
            ),
            "reference_predictions_sha256": digest(evidence / "epoch-2-heldout.jsonl"),
            "data_manifest_sha256": "0f47bb1bf49a868255cef12d4542a2b71fd63974872e6ab2308be1b2d488426b",
            "model_source": "gianghuongtruong/notebook-zaic26-asr-gipformer15-ft/3",
            "icefall_revision": support_manifest["icefall_revision"],
        },
    )
    atomic_json(
        dataset / "probe-package.json",
        {
            "kind": "gipformer-runtime-parity-v1",
            "files_sha256": {
                str(path.relative_to(dataset)).replace("\\", "/"): digest(path)
                for path in sorted(dataset.rglob("*"))
                if path.is_file()
            },
        },
    )
    dataset_ref = owner + "/dataset-zaic26-gipformer-runtime-g0"
    atomic_json(
        upload / "dataset-metadata.json",
        {"id": dataset_ref, "title": dataset_title, "licenses": [{"name": "other"}]},
    )
    pin = digest(dataset / "probe-package.json")
    archive_path = upload / "probe-code.tgz.bin"
    with tarfile.open(archive_path, "w:gz") as archive:
        archive.add(dataset, arcname="code")
    archive_pin = digest(archive_path)
    source = f"""MODE = "full"  # "preflight" = 4 audio; "full" = preflight then all 350; no training
from pathlib import Path
import hashlib, json, sys, tarfile
packages = [p for p in Path("/kaggle/input").rglob("probe-code.tgz.bin") if hashlib.sha256(p.read_bytes()).hexdigest() == {archive_pin!r}]
assert len(packages) == 1, "Attach the exact code package"
destination = Path("/kaggle/temp/gipformer-probe-code")
destination.mkdir(parents=True, exist_ok=False)
with tarfile.open(packages[0]) as archive:
    for member in archive.getmembers():
        assert (destination / member.name).resolve().is_relative_to(destination.resolve()) and (member.isfile() or member.isdir())
    archive.extractall(destination, filter="data")
bundle = destination / "code"
manifest = bundle / "probe-package.json"
assert hashlib.sha256(manifest.read_bytes()).hexdigest() == {pin!r}
for name, expected in json.loads(manifest.read_text())["files_sha256"].items():
    target = (bundle / name).resolve()
    assert target.is_relative_to(bundle.resolve()) and hashlib.sha256(target.read_bytes()).hexdigest() == expected
sys.path.insert(0, str(bundle / "scripts"))
from gipformer_probe_bootstrap import launch
launch(bundle, MODE)
"""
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
            "cells": [
                {
                    "cell_type": "code",
                    "metadata": {},
                    "execution_count": None,
                    "outputs": [],
                    "source": source.splitlines(keepends=True),
                }
            ],
        },
    )
    atomic_json(
        kernel / "kernel-metadata.json",
        {
            "id": owner + "/notebook-zaic26-gipformer-runtime-g0",
            "title": title,
            "code_file": "notebook.ipynb",
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": True,
            "enable_internet": True,
            "machine_shape": "NvidiaTeslaT4",
            "docker_image_pinning_type": "original",
            "docker_image": "gcr.io/kaggle-private-byod/python@sha256:de153e6d303881930c51286216393d56f56b26458d0661350305a1e8144eea01",
            "dataset_sources": [
                dataset_ref,
                "thanhthanh0217/dataset-zaic26-v7-b-asr2-epoch-01",
            ],
            "kernel_sources": ["gianghuongtruong/notebook-zaic26-asr-gipformer15-ft/3"],
            "competition_sources": [],
        },
    )
    return {
        "dataset": dataset_ref,
        "notebook": owner + "/notebook-zaic26-gipformer-runtime-g0",
        "package_sha256": pin,
        "archive_sha256": archive_pin,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("output", "support", "evidence"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--owner", required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.output, args.support, args.evidence, args.owner)))


if __name__ == "__main__":
    main()
