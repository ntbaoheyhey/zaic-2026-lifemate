"""Qualify the exact offline BEST package on twenty retained public inputs."""

from __future__ import annotations

import argparse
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


def relative_file(root, name):
    root = Path(root).resolve()
    path = Path(name)
    target = (root / path).resolve()
    if path.is_absolute() or ".." in path.parts or not target.is_relative_to(root):
        raise ValueError("Artifact path escapes its pinned root")
    return target


def checked_files(root, pins):
    if not pins:
        raise ValueError("Require a nonempty pinned file inventory")
    checked = {}
    for name, expected in pins.items():
        path = relative_file(root, name)
        if not path.is_file() or sha(path) != expected:
            raise ValueError("Artifact hash mismatch: " + name)
        checked[name] = path
    return checked


def check_public_rows(rows):
    if len(rows) != 20 or len({r["id"] for r in rows}) != 20:
        raise ValueError("Require exactly twenty distinct public inputs")
    for row in rows:
        if (
            not row["id"].startswith("public_")
            or {"label", "final_state", "audio_text"} & row.keys()
        ):
            raise ValueError("Qualification cannot contain evaluation supervision")
        for turn in row.get("history", []):
            if {"label", "final_state"} & turn.keys() or (
                turn.get("role") == "user" and {"text", "audio_text"} & turn.keys()
            ):
                raise ValueError("Qualification history contains supervision")
    return hashlib.sha256("\n".join(r["id"] for r in rows).encode()).hexdigest()


def validate(plan):
    if any(
        plan.get(k) != v
        for k, v in {
            "authorization": "USER-APPROVED v21",
            "mode": "baked-best-cuda20",
            "training": False,
            "promotion": False,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "samples": 20,
            "hard_wall_seconds": 3600,
        }.items()
    ):
        raise ValueError("Require the inference-only BEST qualification contract")
    expected = {
        "release/package/models/llm/model.safetensors",
        "release/package/models/asr/model.safetensors",
    }
    if set(plan["weights"]) != expected:
        raise ValueError("Require the two exact baked offline checkpoints")
    for name, item in plan["weights"].items():
        relative_file(".", name)
        if Path(item["filename"]).name != item["filename"] or item["bytes"] <= 0:
            raise ValueError("Invalid immutable weight attachment")


def stage_assets(input_root, destination, plan):
    """Hydrate Kaggle's expanded small-file archive and separate weight files."""
    validate(plan)
    input_root, destination = Path(input_root), Path(destination)
    if destination.exists():
        raise ValueError("Never replace a qualification staging directory")
    matches = [
        p
        for p in input_root.rglob("baked-assets.json")
        if sha(p) == plan["assets_manifest_sha256"]
    ]
    if len(matches) != 1:
        raise ValueError("Require one exact expanded assets manifest")
    manifest = json.loads(matches[0].read_text())
    sources = checked_files(matches[0].parent, manifest["files_sha256"])
    if set(sources) & set(plan["weights"]):
        raise ValueError("Weight attachment overlaps the assets inventory")
    for name, item in plan["weights"].items():
        matches = list(input_root.rglob(item["filename"]))
        if len(matches) != 1 or matches[0].stat().st_size != item["bytes"]:
            raise ValueError("Require exactly one complete weight attachment")
        if sha(matches[0]) != item["sha256"]:
            raise ValueError("Uploaded weight bytes differ from the final package")
        sources[name] = matches[0]
    destination.mkdir(parents=True)
    for name, source in sources.items():
        target = relative_file(destination, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    return manifest


def prepare(repo, release, public_input, output):
    from artifact_copy import copy_artifact
    from submission_entrypoint import verify_package

    repo, release, public_input, output = map(
        Path, (repo, release, public_input, output)
    )
    if output.exists():
        raise ValueError("Never replace a prepared qualification")
    meta = json.loads((release / "release.json").read_text())
    package = verify_package(release / "package")
    if (
        meta["package_sha256"] != sha(release / "package/package.json")
        or package.get("requires_model_download") is not False
        or package["best_id"] != meta["best_id"]
        or meta["best_snapshot_sha256"] != sha(repo / "research/lifemate/BEST.json")
    ):
        raise ValueError("Qualification must use the exact current BEST package")
    manifest = json.loads((public_input / "manifest.json").read_text())
    public_files = checked_files(public_input, manifest["files_sha256"])
    rows = [
        json.loads(r)
        for r in public_files["data/public_test/public_test.jsonl"]
        .read_text()
        .splitlines()
    ]
    ids_hash = check_public_rows(rows)
    if manifest["samples"] != 20 or manifest["ids_sha256"] != ids_hash:
        raise ValueError("Public qualification selection changed")
    package_files = checked_files(release / "package", package["files_sha256"])
    all_sources = {"release/package/" + n: p for n, p in package_files.items()}
    for name in ("release.json", "cuda_release_entrypoint.py", "package/package.json"):
        all_sources["release/" + name] = release / name
    all_sources.update({"public-input/" + n: p for n, p in public_files.items()})
    all_sources["offline-guard/v21_offline_guard.py"] = (
        repo / "scripts/v21_offline_guard.py"
    )
    assets = output / "assets"
    folder = output / "input"
    assets.mkdir(parents=True)
    folder.mkdir()
    weights = {}
    for name, source in all_sources.items():
        digest = sha(source)
        if name.endswith("/model.safetensors"):
            filename = "baked-" + digest + ".safetensors"
            copy_artifact(source, folder / filename)
            weights[name] = {
                "filename": filename,
                "sha256": digest,
                "bytes": source.stat().st_size,
            }
        else:
            target = relative_file(assets, name)
            target.parent.mkdir(parents=True, exist_ok=True)
            copy_artifact(source, target)
    (assets / "offline-guard/sitecustomize.py").write_text(
        "from v21_offline_guard import install\ninstall()\n"
    )
    asset_manifest = {
        "files_sha256": {
            str(p.relative_to(assets)): sha(p)
            for p in sorted(assets.rglob("*"))
            if p.is_file()
        }
    }
    (assets / "baked-assets.json").write_text(
        json.dumps(asset_manifest, indent=2) + "\n"
    )
    with tarfile.open(
        folder / "baked-assets.tar.gz", "w:gz", compresslevel=1
    ) as archive:
        for p in sorted(assets.rglob("*")):
            if p.is_file():
                archive.add(p, arcname=str(p.relative_to(assets)), recursive=False)
    plan = {
        "job": output.name,
        "authorization": "USER-APPROVED v21",
        "mode": "baked-best-cuda20",
        "training": False,
        "promotion": False,
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
        "samples": 20,
        "hard_wall_seconds": 3600,
        "files": {},
        "best_id": meta["best_id"],
        "release_sha256": sha(release / "release.json"),
        "package_sha256": meta["package_sha256"],
        "runtime": meta["runtime"],
        "weights": weights,
        "ids_sha256": ids_hash,
        "assets_manifest_sha256": sha(assets / "baked-assets.json"),
        "assets_archive_sha256": sha(folder / "baked-assets.tar.gz"),
    }
    validate(plan)
    raw = json.dumps(plan).encode()
    packed = zlib.compress(raw, 9)
    worker = Path(__file__).read_bytes()
    (output / "plan.local.json").write_bytes(raw)
    (folder / "smoke-plan.zlib").write_bytes(packed)
    (folder / "smoke-worker.py").write_bytes(worker)
    digest = lambda b: hashlib.sha256(b).hexdigest()
    code = f"""import hashlib,json,os,signal,subprocess,sys,time,zlib
from pathlib import Path
started=time.monotonic()
matches=[p for p in Path('/kaggle/input').rglob('smoke-plan.zlib') if hashlib.sha256(p.read_bytes()).hexdigest()=={digest(packed)!r}]
if len(matches)!=1:raise ValueError('Require one pinned BEST smoke plan')
raw=zlib.decompress(matches[0].read_bytes());worker_bytes=(matches[0].parent/'smoke-worker.py').read_bytes()
if hashlib.sha256(raw).hexdigest()!={digest(raw)!r} or hashlib.sha256(worker_bytes).hexdigest()!={digest(worker)!r}:raise ValueError('Qualification bytes changed')
plan=Path('/kaggle/working/smoke-plan.json');plan.write_bytes(raw)
worker=Path('/kaggle/working/smoke-worker.py');worker.write_bytes(worker_bytes)
process=subprocess.Popen([sys.executable,str(worker),'run','--plan',str(plan)],start_new_session=True)
try:code=process.wait(timeout=max(1,3560-(time.monotonic()-started)))
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':3600}}))
if code:raise RuntimeError('Preserve partial BEST smoke evidence; no automatic inference retry')
"""
    compile(code, "best-smoke-notebook", "exec")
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
        "authorization": "USER-APPROVED v21",
        "samples": 20,
        "training": False,
        "promotion": False,
        "hard_wall_seconds": 3600,
        "estimate_hours": 1,
        "required_quota_hours": 1,
        "worker_file": "smoke-worker.py",
        "arm": "P5-BEST-CUDA20",
        "plan_sha256": digest(raw),
        "worker_sha256": digest(worker),
        "notebook_sha256": sha(kernel / "notebook.ipynb"),
        "ids_sha256": ids_hash,
    }
    (output / "preflight.json").write_text(json.dumps(pre, indent=2) + "\n")
    return pre


def run(plan_path):
    plan = json.loads(Path(plan_path).read_text())
    validate(plan)
    deadline = time.monotonic() + 3500
    stage = Path("/kaggle/temp") / plan["job"]
    stage_assets("/kaggle/input", stage, plan)
    work = Path("/kaggle/working")
    release = stage / "release"
    if sha(release / "release.json") != plan["release_sha256"]:
        raise ValueError("Release metadata changed")
    rows = [
        json.loads(r)
        for r in (stage / "public-input/data/public_test/public_test.jsonl")
        .read_text()
        .splitlines()
    ]
    if check_public_rows(rows) != plan["ids_sha256"]:
        raise ValueError("Qualification IDs changed")
    constraints = work / "runtime-constraints.txt"
    pins = dict(plan["runtime"]["packages"], torch=plan["runtime"]["torch_version"])
    constraints.write_text(
        "".join(k + "==" + v + "\n" for k, v in sorted(pins.items()))
    )
    with (work / "install.log").open("x") as log:
        commands = [
            [
                sys.executable,
                "-m",
                "pip",
                "uninstall",
                "-y",
                "torchao",
                "causal-conv1d",
            ],
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--only-binary=:all:",
                "-c",
                str(constraints),
            ]
            + [k + "==" + v for k, v in plan["runtime"]["packages"].items()],
        ]
        for command in commands:
            subprocess.run(
                command,
                check=True,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=min(900, max(1, deadline - time.monotonic())),
            )
    (work / "input-provenance.json").write_text(
        json.dumps(
            {
                "job": plan["job"],
                "plan_sha256": sha(plan_path),
                "training": False,
                "promotion": False,
                "samples": 20,
                "ids_sha256": plan["ids_sha256"],
                "package_sha256": plan["package_sha256"],
                "release_sha256": plan["release_sha256"],
                "python_socket_guard": True,
                "os_network_namespace_isolated": False,
                "weight_sha256": {n: r["sha256"] for n, r in plan["weights"].items()},
            },
            indent=2,
        )
        + "\n"
    )
    shutil.copyfile(release / "release.json", work / "release.json")
    env = dict(
        os.environ,
        PYTHONPATH=str(stage / "offline-guard"),
        CUDA_VISIBLE_DEVICES="0",
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        PYTHONDONTWRITEBYTECODE="1",
        TOKENIZERS_PARALLELISM="false",
    )
    command = [
        sys.executable,
        str(release / "cuda_release_entrypoint.py"),
        "--release",
        str(release / "release.json"),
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
    for name in ("repo", "release", "public-input", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    r = sub.add_parser("run")
    r.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        print(
            json.dumps(prepare(args.repo, args.release, args.public_input, args.output))
        )
    else:
        run(args.plan)


if __name__ == "__main__":
    main()
