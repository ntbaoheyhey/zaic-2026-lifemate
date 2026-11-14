"""Bounded four-rollout R sampling on the pinned F5 agent, with local labels only."""

from __future__ import annotations

import argparse
import base64
import json
import os
import signal
import subprocess
import sys
import time
from collections import defaultdict, deque
from contextlib import ExitStack
from pathlib import Path


def ordered_tasks(tasks):
    """Prefer measured failures while rotating tools, preserving every task once."""
    result = []
    for hard in (True, False):
        groups = defaultdict(deque)
        for task in tasks:
            if bool(task.get("known_hard")) == hard:
                groups[task.get("tool", task["pool"])].append(task)
        while groups:
            for key in sorted(groups):
                result.append(groups[key].popleft())
                if not groups[key]:
                    del groups[key]
    return result


def inference_rows(bundle, shard):
    from v20_g1_evaluate import verify_files
    from v25_card_eval import validate_visible

    from lifemate.data import read_jsonl

    manifest = json.loads((bundle / "manifest.json").read_text())
    verify_files(bundle, manifest["files_sha256"])
    rows = read_jsonl(bundle / "gold.jsonl")
    validate_visible(rows)
    ids = [r["id"] for r in rows]
    tasks = manifest["tasks"]
    if (
        type(shard) is not int
        or shard not in range(4)
        or manifest["kind"] not in ("train", "synth")
        or manifest["ids"] != ids
        or [t["id"] for t in tasks] != ids
        or len(set(ids)) != len(ids)
        or set(ids) != set(manifest["initial_state_hashes"])
        or manifest["evaluation_labels_uploaded"] is not False
        or manifest["final_states_uploaded"] is not False
        or manifest["rollouts_per_task"] != 4
        or any(s.startswith(("public_", "private_", "test_")) for s in ids)
        or any("scoring" in n for n in manifest["files_sha256"])
        or any(bundle.rglob("*scoring*"))
    ):
        raise ValueError("R requires four disjoint shards of pinned label-free tasks")
    indexed = {r["id"]: r for r in rows}
    return [indexed[t["id"]] for t in ordered_tasks(tasks)[shard::4]], manifest


def validate_plan(plan):
    if (
        plan["authorization"] != "USER-APPROVED v25-D R sampling"
        or plan["training"] is not False
        or plan["hard_wall_seconds"] != 7200
        or plan["sampling_total_wall_seconds"] != 28800
        or type(plan["job_index"]) is not int
        or plan["job_index"] not in (0, 1)
        or plan["evaluation_labels_uploaded"] is not False
        or plan["final_states_uploaded"] is not False
        or plan["spec"]["alpha"] != 1.0
        or plan["spec"]["inference_transform"] != "untied-merge-cache-i10"
        or plan.get("tool_cards") is not None
        or any("scoring" in n or n.startswith("pools/") for n in plan["pins"])
    ):
        raise ValueError("R sampling must retain its parent and eight-hour total cap")


def panel(stage, training, base, output, shard, deadline):
    from submission_entrypoint import runtime_config
    from submission_runtime import HardWatchdog
    from v21_offline_guard import install
    from v25_sampling import SampledGoldSample, rollout_seed, sampling_options

    from lifemate.run_io import RunStore, atomic_json

    install()
    rows, manifest = inference_rows(stage / "tasks", shard)
    plan = json.loads((stage / "config.json").read_text())
    settings = {
        "root": str(stage / "tasks/data"),
        "split": "train",
        "model": str(base),
        "config": runtime_config(
            {**plan["spec"]["controller"], "timeout": 50}, measurement_budget=True
        ),
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "fewshot": None,
        "initial_state_hashes": manifest["initial_state_hashes"],
        "training": str(training),
        "fit_spec": plan["spec"],
    }
    watchdog = HardWatchdog(
        SampledGoldSample, settings, startup=600, seconds=50, measurement_budget=True
    )
    ids = [row["id"] for row in rows]
    finished = 0
    try:
        with ExitStack() as stack:
            stores = [
                stack.enter_context(
                    RunStore(
                        output / f"rollout-{index}.jsonl",
                        {"panel": "R", "rollout_index": index, "status": "running"},
                        ids,
                        resume=False,
                    )
                )
                for index in range(4)
            ]
            # Interleave all four attempts per task. Budget exhaustion cannot
            # turn an unobserved sample into an all-fail training target.
            for position, row in enumerate(rows):
                for index, store in enumerate(stores):
                    if time.monotonic() + 55 >= deadline:
                        return
                    directory = output / "attempts" / f"{position:06d}-{index}"
                    if directory.exists():
                        raise ValueError("Do not repeat an uncertain R attempt")
                    result = watchdog.run({**row, "rollout_index": index}, directory)
                    expected = {
                        "index": index,
                        "seed": rollout_seed(row["id"], index),
                        **sampling_options(index),
                    }
                    trace = result["trace"]
                    if (
                        not trace["timed_out"]
                        and not trace["execution_error"]
                        and trace.get("sampling") != expected
                    ):
                        raise ValueError("Successful rollout lacks sampling provenance")
                    trace["sampling_requested"] = expected
                    store.append(result["prediction"], trace)
                finished += 1
            for store in stores:
                store.update_metadata({"status": "complete"})
    finally:
        watchdog.close()
        atomic_json(
            output / "coverage.json",
            {"expected_tasks": len(rows), "complete_tasks": finished, "shard": shard},
        )


def prepare(repo, reference, tasks, output, job_index):
    from v22_assets import expand_assets
    from v22_jobs import digest, seal
    from v22_training import sha

    from lifemate.run_io import atomic_json

    if output.exists():
        raise ValueError("Preserve sealed sampling plans")
    parent = json.loads((reference / "plan.local.json").read_text())
    checked = json.loads((reference / "cpu-preflight.json").read_text())
    if sha(reference / "plan.local.json") != checked["plan_sha256"]:
        raise ValueError("Pinned F5 parent plan changed")
    parent = expand_assets(parent, reference.parent / "shared-assets")
    receipt = json.loads((tasks / "receipt.json").read_text())
    if (
        sha(tasks / "bundle/manifest.json") != receipt["manifest_sha256"]
        or sha(tasks / "scoring.local.jsonl") != receipt["scoring_sha256"]
    ):
        raise ValueError("Pinned R tasks or local labels changed")
    selected = []
    for shard in (job_index * 2, job_index * 2 + 1):
        rows, _ = inference_rows(tasks / "bundle", shard)
        selected.extend(r["id"] for r in rows)
    # Use the same sealed source as the paired parent; no live A edits enter R.
    files = {
        name: base64.b64decode(raw, validate=True)
        for name, raw in parent["files"].items()
        if name.startswith(("src/", "scripts/"))
    }
    for name, raw in files.items():
        if digest(raw) != parent["pins"][name]:
            raise ValueError("Pinned parent source changed")
    for name in ("v25_r_rollouts", "v25_sampling", "v25_card_eval"):
        files["scripts/" + name + ".py"] = (
            Path(__file__).with_name(name + ".py").read_bytes()
        )
    task_manifest = json.loads((tasks / "bundle/manifest.json").read_text())
    for name in ["manifest.json", *task_manifest["files_sha256"]]:
        files["tasks/" + name] = (tasks / "bundle" / name).read_bytes()
    plan = {
        "job": output.parent.name,
        "authorization": "USER-APPROVED v25-D R sampling",
        "training": False,
        "hard_wall_seconds": 7200,
        "sampling_total_wall_seconds": 28800,
        "job_index": job_index,
        "pool": receipt["kind"],
        "model": parent["model"],
        "packages": parent["packages"],
        "spec": parent["config"]["fixed_fit_spec"],
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
        "task_manifest_sha256": receipt["manifest_sha256"],
        "files": {name: base64.b64encode(raw).decode() for name, raw in files.items()},
        "pins": {name: digest(raw) for name, raw in files.items()},
    }
    validate_plan(plan)
    report = seal(plan, files["scripts/v25_r_rollouts.py"], output)
    report.update(
        passed=True,
        selected_tasks=len(selected),
        local_scoring_sha256=receipt["scoring_sha256"],
        task_manifest_sha256=receipt["manifest_sha256"],
        required_private_datasets=checked["required_private_datasets"],
        inference_delta="Training-only sampling: one greedy plus three temperature0.8/top-p0.95 rollouts",
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        gate="At least300 fully observed fixable tasks; incomplete tasks are unobserved",
    )
    atomic_json(output / "cpu-preflight.json", report)
    return report


def run(plan):
    validate_plan(plan)
    stage = Path("/kaggle/temp") / plan["job"]
    work = Path("/kaggle/working")
    deadline = time.monotonic() + plan["hard_wall_seconds"] - 100
    for name, encoded in plan["files"].items():
        import hashlib

        raw = base64.b64decode(encoded, validate=True)
        path = (stage / name).resolve()
        if (
            not path.is_relative_to(stage)
            or hashlib.sha256(raw).hexdigest() != plan["pins"][name]
        ):
            raise ValueError("R source pin or path mismatch")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    from v20_g1_evaluate import verify_fit_checkpoint
    from v20_model_download import download_model
    from v25_train_worker import command
    from v208_g1_eval_worker import locate_training

    from lifemate.run_io import atomic_json

    for index, args in enumerate(
        [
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
                *[k + "==" + v for k, v in plan["packages"].items()],
            ],
        ]
    ):
        if command(
            args,
            os.environ.copy(),
            work / f"install-{index}.log",
            min(deadline, time.monotonic() + 900),
        ):
            raise RuntimeError("Pinned installation failed")
    training = locate_training(
        Path("/kaggle/input"), plan["spec"], flat_destination=stage / "parent"
    )
    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 1200, time.monotonic() + 900))
    verify_fit_checkpoint(training, base, plan["spec"])
    atomic_json(stage / "config.json", plan)
    atomic_json(
        work / "input-provenance.json",
        {
            "job": plan["job"],
            "file_pins": plan["pins"],
            "spec": plan["spec"],
            "task_manifest_sha256": plan["task_manifest_sha256"],
            "training": False,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "single_gpu_per_process": True,
        },
    )
    processes, logs = [], []
    try:
        for device in (0, 1):
            shard = 2 * plan["job_index"] + device
            inference_rows(stage / "tasks", shard)
            log = (work / f"r-p{shard}.log").open("w")
            logs.append(log)
            processes.append(
                subprocess.Popen(
                    [
                        sys.executable,
                        str(stage / "scripts/v25_r_rollouts.py"),
                        "panel",
                        "--stage",
                        str(stage),
                        "--training",
                        str(training),
                        "--base",
                        str(base),
                        "--output",
                        str(work / f"r-p{shard}"),
                        "--shard",
                        str(shard),
                        "--deadline",
                        str(deadline - 10),
                    ],
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                    env=dict(
                        os.environ,
                        CUDA_VISIBLE_DEVICES=str(device),
                        PYTHONPATH=str(stage / "scripts")
                        + os.pathsep
                        + str(stage / "src"),
                        HF_HUB_OFFLINE="1",
                        TRANSFORMERS_OFFLINE="1",
                        TOKENIZERS_PARALLELISM="false",
                    ),
                )
            )
        codes = [p.wait(timeout=max(1, deadline - time.monotonic())) for p in processes]
        if any(codes):
            raise RuntimeError("Retain partial R trajectories and failure logs")
    finally:
        for process in processes:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
        for log in logs:
            log.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path)
    sub = parser.add_subparsers(dest="mode")
    prep = sub.add_parser("prepare")
    for name in ("repo", "reference", "tasks", "output"):
        prep.add_argument("--" + name, type=Path, required=True)
    prep.add_argument("--job-index", type=int, choices=(0, 1), required=True)
    evaluate = sub.add_parser("panel")
    for name in ("stage", "training", "base", "output"):
        evaluate.add_argument("--" + name, type=Path, required=True)
    evaluate.add_argument("--shard", type=int, choices=range(4), required=True)
    evaluate.add_argument("--deadline", type=float, required=True)
    args = vars(parser.parse_args())
    mode, plan = args.pop("mode"), args.pop("plan")
    if plan is not None and mode is None:
        run(json.loads(plan.read_text()))
    elif mode == "prepare" and plan is None:
        print(json.dumps(prepare(**args)))
    elif mode == "panel" and plan is None:
        panel(**args)
    else:
        parser.error("Use a sealed --plan, prepare, or panel")


if __name__ == "__main__":
    main()
