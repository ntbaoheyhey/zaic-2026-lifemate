"""Label-free gold-text inference on pinned invented sources, one GPU per process."""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path


def inference_rows(bundle, index):
    from v20_g1_evaluate import verify_files

    from lifemate.data import read_jsonl

    manifest = json.loads((bundle / "manifest.json").read_text())
    verify_files(bundle, manifest["files_sha256"])
    rows = read_jsonl(bundle / "gold.jsonl")
    ids = [r["id"] for r in rows]
    if (
        not manifest.get("invented_fixtures_only")
        or manifest["ids"] != ids
        or len(set(ids)) != len(ids)
        or any(s.startswith(("public_", "private_")) for s in ids)
        or any(set(r) != {"id", "context", "history", "audio_text"} for r in rows)
        or (bundle / "scoring.jsonl").exists()
        or index not in (0, 1)
    ):
        raise ValueError("Mining requires distinct invented label-free sources")
    return rows[index::2], manifest


def panel(stage, training, base, output, index):
    from submission_entrypoint import runtime_config
    from submission_runtime import HardWatchdog, run_guarded_samples
    from v20_g1_evaluate import G1GoldSample

    from lifemate.run_io import RunStore

    bundle = stage / "synth-hold"
    rows, manifest = inference_rows(bundle, index)
    spec = json.loads((stage / "spec.json").read_text())
    if spec["alpha"] != 1.0:
        raise ValueError("Mining uses the measured alpha-one checkpoint")
    settings = {
        "root": str(bundle / "data"),
        "split": "train",
        "model": str(base),
        "config": runtime_config(
            {**spec["controller"], "timeout": 50}, measurement_budget=True
        ),
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "fewshot": None,
        "initial_state_hashes": manifest["initial_state_hashes"],
        "training": str(training),
        "fit_spec": spec,
    }
    watchdog = HardWatchdog(
        G1GoldSample, settings, startup=600, seconds=50, measurement_budget=True
    )
    ids = [r["id"] for r in rows]
    with RunStore(
        output,
        {
            "panel": "SYNTH_HARD",
            "watchdog_seconds": 50,
            "status": "running",
            "invented_fixtures_only": True,
        },
        ids,
        resume=False,
    ) as store:
        run_guarded_samples(
            rows, store, watchdog, output.parent / (output.stem + "-attempts")
        )
        store.update_metadata({"status": "complete"})


def run(plan):
    if (
        plan["authorization"] != "USER-APPROVED v24-A V7"
        or plan["training"] is not False
        or not 0 < plan["hard_wall_seconds"] <= 7200
        or any("scoring" in n or n.startswith("pools/") for n in plan["files"])
    ):
        raise ValueError("Require bounded label-free hard-example inference")
    stage = Path("/kaggle/temp") / plan["job"]
    work = Path("/kaggle/working")
    deadline = time.monotonic() + plan["hard_wall_seconds"] - 100
    # Bootstrap only the sealed, hash-verified source before importing helpers.
    import base64
    import hashlib

    for name, encoded in plan["files"].items():
        path = (stage / name).resolve()
        data = base64.b64decode(encoded, validate=True)
        if (
            not path.is_relative_to(stage)
            or hashlib.sha256(data).hexdigest() != plan["pins"][name]
        ):
            raise ValueError("Mining source pin or path mismatch")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    with (work / "install.log").open("w") as log:
        for command in (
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
        ):
            subprocess.run(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=min(900, max(1, deadline - time.monotonic())),
            )
    from v20_g1_evaluate import verify_fit_checkpoint
    from v20_model_download import download_model
    from v208_g1_eval_worker import locate_training

    from lifemate.run_io import atomic_json

    spec = json.loads((stage / "spec.json").read_text())
    training = locate_training(
        Path("/kaggle/input"), spec, flat_destination=stage / "retained-training"
    )
    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 1200, time.monotonic() + 900))
    verify_fit_checkpoint(training, base, spec)
    for index in (0, 1):
        inference_rows(stage / "synth-hold", index)
    atomic_json(
        work / "input-provenance.json",
        {
            "job": plan["job"],
            "file_pins": plan["pins"],
            "training": False,
            "spec": spec,
            "watchdog_seconds": 50,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "single_gpu_per_process": True,
        },
    )
    processes, logs = [], []
    try:
        for index in (0, 1):
            log = (work / f"mining-p{index}.log").open("w")
            logs.append(log)
            command = [
                sys.executable,
                str(stage / "scripts/v24_mining.py"),
                "panel",
                "--stage",
                str(stage),
                "--training",
                str(training),
                "--base",
                str(base),
                "--output",
                str(work / f"mining-p{index}.jsonl"),
                "--index",
                str(index),
            ]
            processes.append(
                subprocess.Popen(
                    command,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                    env=dict(
                        os.environ,
                        CUDA_VISIBLE_DEVICES=str(index),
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
            raise RuntimeError("Retain partial mining predictions and failure logs")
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
    evaluation = sub.add_parser("panel")
    for name in ("stage", "training", "base", "output"):
        evaluation.add_argument("--" + name, type=Path, required=True)
    evaluation.add_argument("--index", type=int, choices=(0, 1), required=True)
    args = parser.parse_args()
    if args.plan is not None and args.mode is None:
        run(json.loads(args.plan.read_text()))
    elif args.mode == "panel" and args.plan is None:
        panel(args.stage, args.training, args.base, args.output, args.index)
    else:
        parser.error("Use --plan for the sealed worker or panel for inference")


if __name__ == "__main__":
    main()
