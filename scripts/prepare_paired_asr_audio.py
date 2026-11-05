"""Build a code-only, private G1 package bound to measured Main200/E5 v1."""

import argparse
import json
import shutil
import tarfile
import wave
from pathlib import Path

from gipformer_package import MODEL_SPEC, NATIVE_SPEC
from paired_asr_audio import CONTROL_BUNDLE_SHA256, CONTROL_SELECTION_SHA256

from lifemate.asr import audio_references
from lifemate.gipformer_runtime import digest
from lifemate.run_io import atomic_json

OVERLAY = (
    "scripts/submission_entrypoint.py",
    "scripts/submission_runtime.py",
    "scripts/cuda_audio.py",
    "scripts/cuda_warmup.py",
    "scripts/gipformer_package.py",
    "scripts/gipformer_abi_check.py",
    "scripts/paired_asr_audio.py",
    "scripts/gipformer_probe_bootstrap.py",
    "scripts/gipformer_cpu_preflight.py",
    "src/lifemate/gipformer_runtime.py",
    "src/lifemate/gipformer_asr.py",
    "src/lifemate/gipformer_worker.py",
    "src/lifemate/numerics.py",
)


def frozen_precision(source, name):
    """Backport only dtype selection, preserving historical generation/deadline code."""
    prefix = ""
    if name == "asr.py":
        marker = "class TransformersASR:"
        if source.count(marker) != 1:
            raise ValueError("Unsupported frozen ASR class")
        prefix, tail = source.split(marker)
        prefix += marker
        source = tail
    pairs = {
        "backends.py": (
            (
                'def __init__(self, model, context_limit=16384, cuda_attention="auto"):',
                'def __init__(self, model, context_limit=16384, cuda_attention="auto", precision="auto"):',
            ),
        ),
        "asr.py": (
            (
                'def __init__(self, model_path, language="Vietnamese", max_tokens=256):',
                'def __init__(self, model_path, language="Vietnamese", max_tokens=256, precision="auto"):',
            ),
        ),
    }[name] + (
        ("dtype = cuda_dtype(torch)", "dtype = cuda_dtype(torch, precision=precision)"),
    )
    for before, after in pairs:
        if source.count(before) != 1:
            raise ValueError("Unsupported frozen precision adapter")
        source = source.replace(before, after)
    return prefix + source


def preflight_indices(bundle):
    rows = [
        json.loads(line)
        for line in (bundle / "data/train/train.jsonl").read_text().splitlines()
    ]
    lengths = []
    for row in rows:
        duration = 0.0
        refs = audio_references(row)
        for relative in refs:
            with wave.open(str(bundle / "data/train" / relative)) as audio:
                duration += audio.getnframes() / audio.getframerate()
        lengths.append((len(refs), duration))
    chosen = {
        0,
        next(i for i, (count, _) in enumerate(lengths) if count > 1),
        max(range(len(rows)), key=lambda i: lengths[i][0]),
        max(range(len(rows)), key=lambda i: lengths[i][1]),
    }
    for index in range(len(rows)):
        if len(chosen) == 4:
            break
        chosen.add(index)
    return sorted(chosen)


def prepare(control, support, output, owner):
    root = Path(__file__).resolve().parents[1]
    control, support, output = map(Path, (control, support, output))
    output.mkdir(parents=True, exist_ok=False)
    code, upload, kernel = output / "code", output / "dataset", output / "kernel"
    for folder in (code, upload, kernel):
        folder.mkdir()
    original = control / "payload/package"
    template = json.loads((original / "package.json").read_text())
    measured = control / "output-v1/package.json"
    if (
        digest(measured)
        != "0c3453ed10adad87e6cda453180802d2bffc88088728afe8158ee80b003adafc"
    ):
        raise ValueError("Not the measured Main/E5 version1 package")
    if digest(control / "payload/dev-a-input/bundle.json") != CONTROL_BUNDLE_SHA256:
        raise ValueError("Wrong frozen dev-A source")
    for name in OVERLAY:
        target = code / "overlay" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            (root / name).read_text(encoding="utf-8"), encoding="utf-8", newline="\n"
        )
    for name in ("backends.py", "asr.py"):
        relative = "src/lifemate/" + name
        if digest(original / relative) != template["files_sha256"][relative]:
            raise ValueError("Frozen inference source changed")
        (code / "overlay" / relative).write_text(
            frozen_precision((original / relative).read_text(), name), newline="\n"
        )
    shutil.copyfile(
        root / "scripts/gipformer_g1_bootstrap.py", code / "gipformer_g1_bootstrap.py"
    )
    support_manifest = json.loads((support / "probe-package.json").read_text())
    shutil.copyfile(
        control / "output-v1/paired-main-requirements.txt",
        code / "control-requirements.txt",
    )
    for name in ("icefall-source.tgz.bin", "gipformer-wheels.json"):
        if digest(support / name) != support_manifest["files_sha256"][name]:
            raise ValueError("Native support differs from passed G0")
        shutil.copyfile(support / name, code / name)
    notebook = json.loads(next((control / "kernel").glob("*.ipynb")).read_text())
    cells = ["".join(c["source"]) for c in notebook["cells"]]
    setup = (
        cells[0]
        + "\n"
        + cells[1]
        + "\n"
        + cells[2].split('    with (WORK / "paired-main.log").open("x") as log:')[0]
    )
    setup = setup.replace(
        'TEMP = WORK.parent / "temp" / "v9-p-main-pair-a152-03"',
        'TEMP = WORK.parent / "temp" / "gipformer-g1"',
    )
    if (
        '"paired-main.log"' in setup
        or 'str(PACKAGE / "scripts/paired_main_audio.py")' in setup
    ):
        raise ValueError("Frozen setup must never run historical evaluation")
    compile(setup, "frozen-setup", "exec")
    (code / "frozen-setup.py").write_text(setup, newline="\n")
    plan = {
        "kind": "G1-ASR-only-paired-live-agent",
        "control_kernel_version": 1,
        "control_dataset": "heyu96/lifemate-v9-p-main-pair-a152-03",
        "control_payload_sha256": digest(control / "payload/kaggle-manifest.json"),
        "control_materialized_sha256": digest(measured),
        "bundle_sha256": CONTROL_BUNDLE_SHA256,
        "selection_sha256": CONTROL_SELECTION_SHA256,
        "runtime_reference": json.loads(
            (original / "configs/control-runtime.json").read_text()
        ),
        "preflight_indices": preflight_indices(control / "payload/dev-a-input"),
        "native_model": MODEL_SPEC,
        "native_spec": NATIVE_SPEC,
        "stages": [
            "preflight4-asr2",
            "preflight4-gipformer",
            "audio152-asr2",
            "audio152-gipformer",
        ],
        "training": False,
        "best_changed": False,
        "protected_source_sha256": {
            name: sha
            for name, sha in template["files_sha256"].items()
            if name.startswith(("src/", "scripts/", "data/"))
            and not (code / "overlay" / name).exists()
        },
        "overlay_sha256": {
            p.relative_to(code / "overlay").as_posix(): digest(p)
            for p in sorted((code / "overlay").rglob("*"))
            if p.is_file()
        },
        "evaluation_policy": "All152 including timeouts; paired source/family uncertainty and protected strata. No automatic promotion.",
    }
    atomic_json(code / "g1-plan.json", plan)
    atomic_json(
        code / "g1-code.json",
        {
            "files_sha256": {
                p.relative_to(code).as_posix(): digest(p)
                for p in sorted(code.rglob("*"))
                if p.is_file()
            }
        },
    )
    with tarfile.open(upload / "g1-code.tgz.bin", "w:gz") as archive:
        archive.add(code, arcname="code")
    archive_sha = digest(upload / "g1-code.tgz.bin")
    source = f"""MODE = "full"  # preflight:4 per arm; full: both preflights then152 per arm
from pathlib import Path
import hashlib, json, sys, tarfile
archives = [p for p in Path("/kaggle/input").rglob("g1-code.tgz.bin") if hashlib.sha256(p.read_bytes()).hexdigest() == {archive_sha!r}]
assert len(archives) == 1, "Attach the exact G1 code dataset"
destination = Path("/kaggle/temp/g1-code")
destination.mkdir(parents=True, exist_ok=False)
with tarfile.open(archives[0]) as archive:
    for member in archive.getmembers():
        assert (destination / member.name).resolve().is_relative_to(destination.resolve()) and (member.isfile() or member.isdir())
    archive.extractall(destination, filter="data")
code = destination / "code"
assert hashlib.sha256((code / "g1-code.json").read_bytes()).hexdigest() == {digest(code / "g1-code.json")!r}
for name, sha in json.loads((code / "g1-code.json").read_text())["files_sha256"].items():
    path = (code / name).resolve()
    assert path.is_relative_to(code) and hashlib.sha256(path.read_bytes()).hexdigest() == sha
sys.path.insert(0, str(code))
from gipformer_g1_bootstrap import launch
launch(code, MODE)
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
    dataset_ref = owner + "/dataset-zaic26-asr-pair-g1"
    atomic_json(
        upload / "dataset-metadata.json",
        {
            "id": dataset_ref,
            "title": "[Dataset]ZAIC26_ASR_Pair_G1",
            "licenses": [{"name": "other"}],
        },
    )
    meta = json.loads((control / "kernel/kernel-metadata.json").read_text())
    meta.pop("id_no", None)
    meta.update(
        id=owner + "/notebook-zaic26-asr-pair-g1",
        title="[Notebook]ZAIC26_ASR_Pair_G1",
        code_file="notebook.ipynb",
        is_private=True,
        dataset_sources=[dataset_ref, plan["control_dataset"]],
        kernel_sources=[*meta["kernel_sources"], NATIVE_SPEC["kernel_source"]],
        docker_image_pinning_type="original",
    )
    atomic_json(kernel / "kernel-metadata.json", meta)
    atomic_json(
        output / "prepared.json",
        {
            "archive_sha256": archive_sha,
            "plan": plan,
            "notebook_sha256": digest(kernel / "notebook.ipynb"),
        },
    )
    return {
        "dataset": dataset_ref,
        "notebook": meta["id"],
        "preflight_indices": plan["preflight_indices"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("control", "support", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--owner", required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.control, args.support, args.output, args.owner)))
