"""Qualify a baked v22 package against its pinned evaluation runner on public20."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tarfile
import time
import zlib
from pathlib import Path


def sha(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def compare(ids, predictions, traces):
    """Permit only exact outputs or strictly shorter, measured timeout prefixes."""
    if len(ids) != 20 or len(set(ids)) != 20:
        raise ValueError("Require the fixed twenty distinct public inputs")
    for arm in ("reference", "release"):
        if any(
            [r["id"] for r in rows] != ids for rows in (predictions[arm], traces[arm])
        ):
            raise ValueError("Incomplete or reordered qualification outputs")
    differences, exact = [], 0
    for index, sid in enumerate(ids):
        pair = {arm: predictions[arm][index] for arm in predictions}
        evidence = {arm: traces[arm][index] for arm in traces}
        valid = all(
            r.get("state_hash")
            and set(r) == {"id", "tool_calls", "state_hash"}
            and isinstance(r["tool_calls"], list)
            for r in pair.values()
        ) and all(not r.get("execution_error") for r in evidence.values())
        if valid and pair["reference"] == pair["release"]:
            exact += 1
            continue
        short = min(pair, key=lambda arm: len(pair[arm]["tool_calls"]))
        long = "release" if short == "reference" else "reference"
        calls, longer = pair[short]["tool_calls"], pair[long]["tool_calls"]
        trace = evidence[short]
        timeout = bool(
            trace.get("timed_out")
            or trace.get("watchdog_fired")
            or trace.get("soft_deadline_reached")
        )
        allowed = bool(
            valid
            and timeout
            and trace.get("state_hash_known")
            and len(calls) < len(longer)
            and calls == longer[: len(calls)]
        )
        differences.append(
            {
                "id": sid,
                "allowed_timeout_prefix": allowed,
                "shorter_arm": short,
                "calls": len(calls),
                "longer_calls": len(longer),
                "stop_reason": trace.get("stop_reason"),
            }
        )
    return {
        "status": "PASS"
        if all(r["allowed_timeout_prefix"] for r in differences)
        else "FAIL",
        "samples": len(ids),
        "exact": exact,
        "timeout_prefixes": sum(r["allowed_timeout_prefix"] for r in differences),
        "differences": differences,
    }


def prepare(repo, checkpoint_plan, public_input, output, *, asr_record=None):
    from v20_g1_evaluate import verify_files
    from v21_baked_smoke import check_public_rows
    from v22_release_prepare import prepare as prepare_context
    from v22_release_selected_asr import validate as validate_asr

    repo, checkpoint_plan, public_input, output = map(
        Path, (repo, checkpoint_plan, public_input, output)
    )
    if output.exists():
        raise ValueError("Never replace a prepared qualification")
    if asr_record is not None:
        validate_asr(asr_record)
    original = json.loads(checkpoint_plan.read_text())
    spec = json.loads(base64.b64decode(original["files"]["spec.json"]))
    manifest = json.loads((public_input / "manifest.json").read_text())
    verify_files(public_input, manifest["files_sha256"])
    rows = [
        json.loads(line)
        for line in (public_input / "data/public_test/public_test.jsonl")
        .read_text()
        .splitlines()
    ]
    ids_hash = check_public_rows(rows)
    if manifest["samples"] != 20 or manifest["ids_sha256"] != ids_hash:
        raise ValueError("Qualification public selection changed")
    packages = {
        k: v
        for k, v in original["packages"].items()
        if k not in {"flash-linear-attention", "fla-core"}
    }
    prepare_context(repo, output / "assets/release", packages, spec["controller"])
    assets = output / "assets"
    write_json(assets / "spec.json", spec)
    # Preserve the actual evaluation source, separately from the new entrypoint.
    for name, encoded in original["files"].items():
        if not name.startswith(("scripts/", "src/", "asr/")):
            continue
        raw = base64.b64decode(encoded, validate=True)
        if hashlib.sha256(raw).hexdigest() != original["pins"][name]:
            raise ValueError("Evaluation source pin changed")
        target = assets / "reference" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    # Use the already measured expanded-mount public input implementation.
    worker = repo / "scripts/v208_public_worker.py"
    shutil.copyfile(worker, assets / "release/package/scripts/v208_public_worker.py")
    release_path = assets / "release/release.json"
    release = json.loads(release_path.read_text())
    release["source_sha256"]["package/scripts/v208_public_worker.py"] = sha(worker)
    write_json(release_path, release)
    shutil.copytree(public_input, assets / "public-input")
    inventory = {
        str(p.relative_to(assets)): sha(p)
        for p in sorted(assets.rglob("*"))
        if p.is_file()
    }
    write_json(assets / "v22-qualification-assets.json", {"files_sha256": inventory})
    folder = output / "input"
    folder.mkdir()
    with tarfile.open(
        folder / "v22-qualification-assets.tar.gz", "w:gz", compresslevel=1
    ) as archive:
        archive.add(assets, arcname="assets")
    plan = {
        "authorization": "USER-APPROVED v22-B",
        "mode": "release-public20",
        "job": output.name,
        "training": False,
        "samples": 20,
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
        "ids_sha256": ids_hash,
        "packages": packages,
        "model": original["model"],
        "source_plan_sha256": sha(checkpoint_plan),
        "reference_asr_mode": "sample-batched",
        "reference_change": "Pinned I10 evaluation runner with generic batched ASR; historical sequential-ASR parity remains a separate failed measurement",
        "assets_sha256": sha(assets / "v22-qualification-assets.json"),
        "hard_wall_seconds": 1800,
        "physical_gpu_hour_cap": 1.0,
    }
    if asr_record is not None:
        plan["selected_asr"] = asr_record
    raw = json.dumps(plan).encode()
    packed = zlib.compress(raw, 9)
    (folder / "v22-qualification-plan.zlib").write_bytes(packed)
    worker = Path(__file__).read_bytes()
    (folder / "v22-qualification-worker.py").write_bytes(worker)
    write_json(output / "plan.local.json", plan)
    code = f"""import hashlib,json,os,signal,subprocess,sys,time,zlib
from pathlib import Path
started=time.monotonic()
matches=[p for p in Path('/kaggle/input').rglob('v22-qualification-plan.zlib') if hashlib.sha256(p.read_bytes()).hexdigest()=={hashlib.sha256(packed).hexdigest()!r}]
if len(matches)!=1:raise ValueError('Require exact qualification input')
raw=zlib.decompress(matches[0].read_bytes())
worker=(matches[0].parent/'v22-qualification-worker.py').read_bytes()
if hashlib.sha256(worker).hexdigest()!={hashlib.sha256(worker).hexdigest()!r}:raise ValueError('Worker changed')
path=Path('/kaggle/working/qualify.py');path.write_bytes(worker)
plan=Path('/kaggle/working/qualification-plan.json');plan.write_bytes(raw)
process=subprocess.Popen([sys.executable,str(path),'run','--plan',str(plan)],start_new_session=True)
try:code=process.wait(timeout=max(1,1760-(time.monotonic()-started)))
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGKILL);process.wait();code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':1800}}))
if code:raise RuntimeError('Qualification failed; retain evidence')
"""
    compile(code, "qualification", "exec")
    kernel = output / "kernel"
    kernel.mkdir()
    write_json(
        kernel / "notebook.ipynb",
        {
            "cells": [
                {
                    "cell_type": "code",
                    "metadata": {},
                    "outputs": [],
                    "execution_count": None,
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
            "nbformat_minor": 5,
        },
    )
    receipt = {
        **plan,
        "estimate_hours": 0.5,
        "required_quota_hours": 0.5,
        "notebook_sha256": sha(kernel / "notebook.ipynb"),
        "worker_sha256": hashlib.sha256(worker).hexdigest(),
        "plan_sha256": sha(output / "plan.local.json"),
    }
    write_json(output / "preflight.json", receipt)
    return receipt


def model_record(root, identity):
    from count_model_tensors import read_headers

    tensors, _ = read_headers(root)
    if any(t["dtype"] != "F16" for t in tensors.values()):
        raise ValueError("Baked inference weights must be FP16")
    return {
        **identity,
        "parameters_conservative": sum(math.prod(t["shape"]) for t in tensors.values()),
        "files_sha256": {
            str(p.relative_to(root)): sha(p)
            for p in sorted(root.rglob("*"))
            if p.is_file()
        },
    }


def bake(settings):
    from types import SimpleNamespace

    from v20_g1_evaluate import attach_adapter

    from lifemate.backends import TransformersBackend

    target = Path(settings["destination"])
    sample = SimpleNamespace(
        backend=TransformersBackend(
            settings["model"], cuda_attention="memory-efficient", precision="float16"
        )
    )
    attach_adapter(sample, settings)
    sample.backend.model.half().cpu().save_pretrained(
        target, safe_serialization=True, max_shard_size="4GB"
    )
    sample.backend.tokenizer.save_pretrained(target)
    write_json(
        target / "merge-receipt.json",
        {
            "spec_sha256": sample.fit_receipt,
            "alpha": sample.fit_alpha,
            "embedding": sample.merge_receipt,
            "parameters": sample.tensor_count,
        },
    )


def reference(settings):
    from v21_offline_guard import install

    install()
    from submission_runtime import HardWatchdog, run_guarded_samples
    from v22_asr_task_eval import PairedASRSample

    from lifemate.data import read_jsonl
    from lifemate.run_io import RunStore

    rows = read_jsonl(Path(settings["root"]) / "public_test/public_test.jsonl")
    output = Path(settings.pop("output"))
    if settings.pop("reference_asr_mode") != "sample-batched":
        raise ValueError("Reference and release must batch the same sample clips")
    metadata = {
        "mode": "live-audio",
        "status": "running",
        "samples": len(rows),
        "asr_mode": "sample-batched",
    }
    watchdog = HardWatchdog(PairedASRSample, settings, seconds=30, startup=600)
    with RunStore(output, metadata, [r["id"] for r in rows], resume=False) as store:
        run_guarded_samples(rows, store, watchdog, output.with_suffix(".watchdog"))
        store.update_metadata(
            {"status": "complete", "model_load_seconds": watchdog.load_seconds}
        )


def run(plan_path):
    plan = json.loads(Path(plan_path).read_text())
    if (
        plan["authorization"] != "USER-APPROVED v22-B"
        or plan["mode"] != "release-public20"
        or plan["training"]
        or plan["samples"] != 20
        or plan["hard_wall_seconds"] != 1800
        or plan["evaluation_labels_uploaded"]
        or plan["final_states_uploaded"]
        or plan.get("reference_asr_mode") != "sample-batched"
    ):
        raise ValueError("Require the bounded public inference qualification")
    deadline = time.monotonic() + 1700
    work = Path("/kaggle/working")
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    inputs = Path("/kaggle/input")
    matches = [
        p
        for p in inputs.rglob("v22-qualification-assets.json")
        if sha(p) == plan["assets_sha256"]
    ]
    if len(matches) != 1:
        raise ValueError("Require one pinned expanded assets mount")
    assets = matches[0].parent
    inventory = json.loads(matches[0].read_text())["files_sha256"]
    for name, expected in inventory.items():
        source = (assets / name).resolve()
        if not source.is_relative_to(assets.resolve()) or sha(source) != expected:
            raise ValueError("Qualification asset changed")
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    with (work / "install.log").open("x") as log:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "uninstall",
                "-y",
                "torchao",
                "causal-conv1d",
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=90,
        )
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--only-binary=:all:"]
            + [k + "==" + v for k, v in plan["packages"].items()],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=600,
        )
    scripts, src = stage / "release/package/scripts", stage / "release/package/src"
    sys.path[:0] = [str(scripts), str(src)]
    from v20_model_download import download_model
    from v208_g1_eval_worker import locate_training, stage_asr

    spec = json.loads((stage / "spec.json").read_text())
    training = locate_training(inputs, spec, flat_destination=stage / "training")
    if selected_asr := plan.get("selected_asr"):
        from v22_release_selected_asr import locate, validate

        asr = locate(inputs, selected_asr)
        asr_identity = validate(selected_asr)
        asr_files = selected_asr["files_sha256"]
    else:
        asr = stage_asr(inputs, stage / "reference/asr", spec["asr_sha256"])
        asr_identity = {
            "name": "ASR2",
            "kind": "qwen",
            "revision": spec["asr_sha256"]["model.safetensors"],
            "licence": "Apache-2.0",
            "release_date": "2026-01-28",
        }
        asr_files = spec["asr_sha256"]
    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 950, time.monotonic() + 600))
    release = work / "release"
    shutil.copytree(stage / "release", release)
    asr_target = release / "package/models/asr"
    asr_target.mkdir(parents=True)
    for name in asr_files:
        (asr_target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(asr / name, asr_target / name)
    from v22_release_entrypoint import configuration

    settings = {
        "root": str(stage / "public-input/data"),
        "split": "public_test",
        "model": str(base),
        "asr_model": str(asr),
        "asr_kind": asr_identity["kind"],
        "training": str(training),
        "fit_spec": spec,
        "config": spec["controller"],
        "cuda_dtype": "float16",
        "cuda_attention": "memory-efficient",
        "fewshot": None,
        "initial_state_hashes": None,
    }
    env = dict(
        os.environ,
        CUDA_VISIBLE_DEVICES="0",
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        PYTHONPATH=os.pathsep.join(map(str, (scripts, src))),
    )
    bake_settings = {**settings, "destination": str(release / "package/models/llm")}
    write_json(stage / "bake.json", bake_settings)
    with (work / "bake.log").open("x") as log:
        subprocess.run(
            [sys.executable, __file__, "bake", "--settings", str(stage / "bake.json")],
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=max(1, deadline - time.monotonic() - 650),
        )
    manifest = json.loads((release / "release.json").read_text())
    manifest.update(
        status="qualification",
        qualification_ids_sha256=plan["ids_sha256"],
        controller=configuration(spec["controller"]),
        checkpoint_spec_sha256=sha(stage / "spec.json"),
        models={
            "llm": model_record(
                release / "package/models/llm",
                {
                    "name": "Qwen/Qwen3-4B-Instruct-2507",
                    "revision": plan["model"]["base_revision"],
                    "licence": "Apache-2.0",
                    "release_date": "2025-08-05",
                    "alpha": spec["alpha"],
                },
            ),
            "asr": model_record(
                asr_target,
                asr_identity,
            ),
        },
    )
    write_json(release / "release.json", manifest)
    write_json(
        stage / "reference.json",
        {
            **settings,
            "output": str(work / "reference.jsonl"),
            "reference_asr_mode": plan["reference_asr_mode"],
        },
    )
    ref_env = dict(
        env,
        CUDA_VISIBLE_DEVICES="1",
        PYTHONPATH=os.pathsep.join(
            map(str, (stage / "reference/scripts", stage / "reference/src", scripts))
        ),
    )
    commands = {
        "reference": (
            [
                sys.executable,
                __file__,
                "reference",
                "--settings",
                str(stage / "reference.json"),
            ],
            ref_env,
        ),
        "release": (
            [
                sys.executable,
                str(release / "package/scripts/v22_release_entrypoint.py"),
                "--qualification-only",
                "--release",
                str(release),
                "--input",
                settings["root"],
                "--split",
                "public_test",
                "--output",
                str(work / "release.jsonl"),
            ],
            env,
        ),
    }
    processes = []
    try:
        for arm, (command, environment) in commands.items():
            log = (work / (arm + ".log")).open("x")
            process = subprocess.Popen(
                command, env=environment, stdout=log, stderr=subprocess.STDOUT
            )
            processes.append((arm, process, log))
        for arm, process, _ in processes:
            if process.wait(timeout=max(1, deadline - time.monotonic())):
                raise RuntimeError(arm + " qualification process failed")
    finally:
        for _, process, log in processes:
            if process.poll() is None:
                process.kill()
            process.wait()
            log.close()

    def records(path):
        return [json.loads(line) for line in path.read_text().splitlines()]

    predictions = {arm: records(work / (arm + ".jsonl")) for arm in commands}
    traces = {arm: records(work / (arm + ".traces.jsonl")) for arm in commands}
    ids = [
        r["id"]
        for r in records(Path(settings["root"]) / "public_test/public_test.jsonl")
    ]
    result = compare(ids, predictions, traces)
    result.update(
        release_sha256=sha(release / "release.json"),
        source_plan_sha256=plan["source_plan_sha256"],
        reference_asr_mode=plan["reference_asr_mode"],
        reference_change=plan["reference_change"],
        offline_socket_guard=True,
        os_network_isolation=False,
        physical_gpu_hour_cap=1.0,
    )
    write_json(work / "parity.json", result)
    print(json.dumps(result), flush=True)
    if result["status"] != "PASS":
        raise RuntimeError("Public20 parity failed; preserve differences")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    for name in ("repo", "checkpoint-plan", "public-input", "output"):
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--asr-record", type=Path)
    p = sub.add_parser("run")
    p.add_argument("--plan", required=True, type=Path)
    for name in ("bake", "reference"):
        p = sub.add_parser(name)
        p.add_argument("--settings", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        print(
            json.dumps(
                prepare(
                    args.repo,
                    args.checkpoint_plan,
                    args.public_input,
                    args.output,
                    asr_record=json.loads(args.asr_record.read_text())
                    if args.asr_record
                    else None,
                )
            )
        )
    elif args.command == "run":
        run(args.plan)
    else:
        globals()[args.command](json.loads(args.settings.read_text()))


if __name__ == "__main__":
    main()
