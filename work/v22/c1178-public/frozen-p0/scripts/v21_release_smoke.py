"""Prepare and run a nonshipping, pinned CUDA20 Solution 2 qualification."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
import zlib
from pathlib import Path


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate(plan):
    if (
        plan.get("authorization") != "USER-APPROVED v21"
        or plan.get("mode") != "solution2-cuda20"
        or plan.get("samples") != 20
        or plan.get("training") is not False
        or plan.get("promotion") is not False
        or plan.get("evaluation_labels_uploaded") is not False
        or plan.get("final_states_uploaded") is not False
        or plan.get("hard_wall_seconds") != 3600
        or set(plan["files"]) != set(plan["pins"])
    ):
        raise ValueError("Require the bounded inference-only CUDA20 contract")
    for name, encoded in plan["files"].items():
        if (
            Path(name).is_absolute()
            or ".." in Path(name).parts
            or not name.startswith(("scripts/", "src/", "asr/"))
            and name not in {"spec.json", "reference.json"}
            or hashlib.sha256(base64.b64decode(encoded, validate=True)).hexdigest()
            != plan["pins"][name]
        ):
            raise ValueError("Qualification source snapshot changed")
    if not {
        "scripts/v21_release.py",
        "scripts/v21_offline_guard.py",
        "scripts/v208_public_worker.py",
        "spec.json",
    } <= set(plan["files"]):
        raise ValueError("Missing qualification entrypoint")


def include_qualification_sources(repo, parent, plan):
    """Include the measured standalone input worker used by the CUDA smoke."""
    repo, parent = Path(repo), Path(parent)
    preflight = json.loads((parent / "preflight.json").read_text())
    worker = parent / "input/public-worker.py"
    if (
        preflight.get("worker_file") != "public-worker.py"
        or sha(worker) != preflight["worker_sha256"]
    ):
        raise ValueError("Measured public staging worker changed")
    sources = {"scripts/v208_public_worker.py": worker.read_bytes()}
    for name in ("scripts/v21_release.py", "scripts/v21_offline_guard.py"):
        sources[name] = (repo / name).read_bytes()
    for name, raw in sources.items():
        plan["files"][name] = base64.b64encode(raw).decode()
        plan["pins"][name] = hashlib.sha256(raw).hexdigest()


def prepare(repo, parent, output):
    repo, parent, output = map(Path, (repo, parent, output))
    if output.exists():
        raise ValueError("Never replace a prepared qualification")
    plan = json.loads((parent / "plan.local.json").read_text())
    source_plan_sha256 = sha(parent / "plan.local.json")
    spec = json.loads(base64.b64decode(plan["files"]["spec.json"]))
    bundle = parent / "public-input"
    if sha(bundle / "manifest.json") != plan["input_manifest_sha256"]:
        raise ValueError("Original public input manifest changed")
    manifest = json.loads((bundle / "manifest.json").read_text())
    from v20_g1_evaluate import verify_files

    from lifemate.asr import audio_references
    from lifemate.data import read_jsonl

    verify_files(bundle, manifest["files_sha256"])
    rows = read_jsonl(bundle / "data/public_test/public_test.jsonl")[:20]
    ids = [row["id"] for row in rows]
    if len(set(ids)) != 20:
        raise ValueError("Require first20 original-order public IDs")
    selected = output / "public-input"
    audio = {"data/public_test/" + ref for row in rows for ref in audio_references(row)}
    states = {"data/public_test/public_test_environment/" + sid + "/" for sid in ids}
    for name in manifest["files_sha256"]:
        if (
            name in audio
            or name.startswith((*states, "data/public_test/zaic_tools/"))
            or name == "data/public_test/public_test_tools_catalog.json"
        ):
            target = selected / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(bundle / name, target)
    dataset = selected / "data/public_test/public_test.jsonl"
    dataset.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    )
    selected_manifest = {
        "samples": 20,
        "training_eligible": False,
        "selection": "first20 of original-order public shard0, independent of predictions",
        "ids_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
        "source_manifest_sha256": plan["input_manifest_sha256"],
        "files_sha256": {
            str(p.relative_to(selected)): sha(p)
            for p in sorted(selected.rglob("*"))
            if p.is_file()
        },
    }
    (selected / "manifest.json").write_text(
        json.dumps(selected_manifest, indent=2) + "\n"
    )
    include_qualification_sources(repo, parent, plan)
    plan.update(
        job=output.name,
        parent_job=spec["job"],
        authorization="USER-APPROVED v21",
        mode="solution2-cuda20",
        training=False,
        promotion=False,
        samples=20,
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        hard_wall_seconds=3600,
        source_plan_sha256=source_plan_sha256,
        ids_sha256=selected_manifest["ids_sha256"],
        input_manifest_sha256=sha(selected / "manifest.json"),
    )
    plan["packages"] = {
        k: v
        for k, v in plan["packages"].items()
        if k not in {"flash-linear-attention", "fla-core"}
    }
    folder = output / "input"
    folder.mkdir(parents=True)
    with tarfile.open(
        folder / "public-input.tar.gz", "w:gz", compresslevel=1
    ) as archive:
        for p in sorted(selected.rglob("*")):
            if p.is_file():
                archive.add(p, arcname=str(p.relative_to(selected)), recursive=False)
    plan["input_archive_sha256"] = sha(folder / "public-input.tar.gz")
    validate(plan)
    raw = json.dumps(plan).encode()
    packed = zlib.compress(raw, 9)
    worker = Path(__file__).read_bytes()
    (output / "plan.local.json").write_bytes(raw)
    (folder / "smoke-plan.zlib").write_bytes(packed)
    (folder / "smoke-worker.py").write_bytes(worker)
    code = f"""import hashlib,json,os,signal,subprocess,sys,time,zlib
from pathlib import Path
started=time.monotonic()
matches=[p for p in Path('/kaggle/input').rglob('smoke-plan.zlib') if hashlib.sha256(p.read_bytes()).hexdigest()=={hashlib.sha256(packed).hexdigest()!r}]
if len(matches)!=1:raise ValueError('Require one pinned qualification plan')
raw=zlib.decompress(matches[0].read_bytes()); worker_bytes=(matches[0].parent/'smoke-worker.py').read_bytes()
if hashlib.sha256(raw).hexdigest()!={hashlib.sha256(raw).hexdigest()!r}:raise ValueError('Plan changed')
if hashlib.sha256(worker_bytes).hexdigest()!={hashlib.sha256(worker).hexdigest()!r}:raise ValueError('Worker changed')
plan=Path('/kaggle/working/smoke-plan.json'); plan.write_bytes(raw)
worker=Path('/kaggle/working/smoke-worker.py'); worker.write_bytes(worker_bytes)
process=subprocess.Popen([sys.executable,str(worker),'run','--plan',str(plan)],start_new_session=True)
try:code=process.wait(timeout=max(1,3560-(time.monotonic()-started)))
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':3600}}))
if code:raise RuntimeError('Preserve partial qualification evidence without retrying samples')
"""
    compile(code, "smoke-notebook", "exec")
    kernel = output / "kernel"
    kernel.mkdir()
    notebook = {
        "cells": [
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": code.splitlines(True),
            }
        ],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            }
        },
        "nbformat": 4,
        "nbformat_minor": 4,
    }
    (kernel / "notebook.ipynb").write_text(json.dumps(notebook, indent=2) + "\n")
    pre = {
        "job": output.name,
        "training": False,
        "promotion": False,
        "samples": 20,
        "hard_wall_seconds": 3600,
        "estimate_hours": 1,
        "required_quota_hours": 1,
        "worker_file": "smoke-worker.py",
        "arm": "P5-CUDA20",
        "plan_sha256": sha(output / "plan.local.json"),
        "worker_sha256": hashlib.sha256(worker).hexdigest(),
        "notebook_sha256": sha(kernel / "notebook.ipynb"),
        "ids_sha256": plan["ids_sha256"],
        "source_plan_sha256": source_plan_sha256,
    }
    (output / "preflight.json").write_text(json.dumps(pre, indent=2) + "\n")
    return pre


def run(plan_path):
    plan = json.loads(Path(plan_path).read_text())
    validate(plan)
    os.environ["CUDA_VISIBLE_DEVICES"] = "0"
    deadline = time.monotonic() + plan["hard_wall_seconds"] - 100
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    for name, encoded in plan["files"].items():
        path = (
            stage / "package" / name
            if name.startswith(("scripts/", "src/"))
            else stage / name
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(encoded, validate=True))
    sys.path[:0] = [str(stage / "package/scripts"), str(stage / "package/src")]
    from v208_g1_eval_worker import locate_training, stage_asr
    from v208_public_worker import stage_public_input

    spec = json.loads((stage / "spec.json").read_text())
    stage_public_input("/kaggle/input", stage / "public-input", plan)
    training = locate_training(
        "/kaggle/input", spec, flat_destination=stage / "retained-training"
    )
    asr = stage_asr("/kaggle/input", stage / "asr", spec["asr_sha256"])
    for name in ["input-provenance.json", spec["checkpoint_record"]] + [
        spec["adapter_directory"] + "/" + item for item in spec["adapter_sha256"]
    ]:
        target = stage / "package/models/training" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(training / name, target)
    for name in spec["asr_sha256"]:
        target = stage / "package/models/asr" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(asr / name, target)
    work = Path("/kaggle/working")
    with (work / "install.log").open("x") as log:
        for command, cap in [
            (
                [
                    sys.executable,
                    "-m",
                    "pip",
                    "uninstall",
                    "-y",
                    "torchao",
                    "causal-conv1d",
                ],
                120,
            ),
            (
                [sys.executable, "-m", "pip", "install", "--only-binary=:all:"]
                + [k + "==" + v for k, v in plan["packages"].items()],
                900,
            ),
        ]:
            subprocess.run(
                command,
                check=True,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=min(cap, max(1, deadline - time.monotonic())),
            )
    from transformers import AutoTokenizer
    from v20_model_download import download_model

    base = stage / "package/models/llm"
    base.parent.mkdir(parents=True, exist_ok=True)
    download_model(plan["model"], base, min(deadline - 1200, time.monotonic() + 900))
    reference = json.loads((stage / "reference.json").read_text())
    tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True)
    if (
        hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
        != reference["template_sha256"]
    ):
        raise ValueError("Qualification tokenizer differs from measured I22")
    shutil.copyfile(stage / "spec.json", stage / "model-spec.json")
    release = {
        "format": "v21-solution2",
        "base_model": "Qwen/Qwen3-4B-Instruct-2507",
        "inference_transform": "untied-merge-cache-i10",
        "watchdog_seconds": 30,
        "context_limit": 16384,
        "status": "cuda-qualification",
        "best_id": None,
        "packages": plan["packages"],
        "model_spec_sha256": sha(stage / "model-spec.json"),
        "source_sha256": {
            "package/" + n: h
            for n, h in plan["pins"].items()
            if n.startswith(("scripts/", "src/"))
        },
        "qualification": {
            "samples": 20,
            "split": "public_test",
            "training": False,
            "promotion": False,
            "ids_sha256": plan["ids_sha256"],
            "model_spec_sha256": sha(stage / "model-spec.json"),
        },
    }
    (stage / "release.json").write_text(json.dumps(release, indent=2) + "\n")
    shutil.copyfile(stage / "release.json", work / "release.json")
    shutil.copyfile(stage / "model-spec.json", work / "model-spec.json")
    (work / "input-provenance.json").write_text(
        json.dumps(
            {
                "job": plan["job"],
                "plan_sha256": sha(plan_path),
                "file_pins": plan["pins"],
                "samples": 20,
                "training": False,
                "promotion": False,
                "ids_sha256": plan["ids_sha256"],
                "source_plan_sha256": plan["source_plan_sha256"],
                "python_socket_guard": True,
                "os_network_namespace_isolated": False,
            },
            indent=2,
        )
        + "\n"
    )
    env = dict(
        os.environ,
        PYTHONPATH=os.pathsep.join(
            [str(stage / "package/scripts"), str(stage / "package/src")]
        ),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        LIFEMATE_OFFLINE_ENFORCE="1",
        PYTHONDONTWRITEBYTECODE="1",
        TOKENIZERS_PARALLELISM="false",
    )
    command = [
        sys.executable,
        str(stage / "package/scripts/v21_release.py"),
        "--qualification-only",
        "--release",
        str(stage),
        "--input",
        str(stage / "public-input/data"),
        "--split",
        "public_test",
        "--output",
        str(work / "public.jsonl"),
    ]
    with (work / "public.log").open("x") as log:
        subprocess.run(
            command,
            check=True,
            stdout=log,
            stderr=subprocess.STDOUT,
            env=env,
            timeout=max(1, deadline - time.monotonic()),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    for name in ("repo", "parent", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    r = sub.add_parser("run")
    r.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        print(json.dumps(prepare(args.repo, args.parent, args.output)))
    else:
        run(args.plan)


if __name__ == "__main__":
    main()
