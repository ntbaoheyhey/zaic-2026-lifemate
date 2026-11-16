"""Measure the selected D checkpoint on A152, one process on one T4."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def commands(stage, training, base, asr, output, watchdog=50):
    assert watchdog == 50
    return [("0", "A152", [
        sys.executable, str(stage / "scripts/v22_asr_task_eval.py"), "evaluate",
        "--bundle", str(stage / "g1-evaluation"), "--training", str(training),
        "--base", str(base), "--spec", str(stage / "spec.json"),
        "--asr-model", str(asr), "--asr-kind", "whisper", "--asr-name", "W-PL",
        "--output", str(output / "A152.jsonl")])]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    if (plan.get("authorization") != "USER-APPROVED v23-A"
        or plan.get("training") is not False
        or plan.get("evaluation_labels_uploaded") is not False
        or plan.get("final_states_uploaded") is not False
        or plan.get("panels") != {"A152": 152}
        or plan.get("watchdog_seconds") != 50
        or not 0 < plan["hard_wall_seconds"] <= 7200
        or set(plan["files"]) != set(plan["pins"])):
        raise ValueError("Require the bounded, label-free A152 measurement")
    started = time.monotonic()
    deadline = started + plan["hard_wall_seconds"] - 100
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    for name, encoded in plan["files"].items():
        path = (stage / name).resolve()
        content = base64.b64decode(encoded, validate=True)
        if (
            not path.is_relative_to(stage)
            or hashlib.sha256(content).hexdigest() != plan["pins"][name]
        ):
            raise ValueError("Sealed input changed or escapes its stage")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    from v208_g1_eval_worker import locate_training, stage_asr

    spec = json.loads((stage / "spec.json").read_text())
    training = locate_training(
        Path("/kaggle/input"), spec, flat_destination=stage / "retained-training"
    )
    asr = stage_asr(Path("/kaggle/input"), stage / "asr", spec["asr_sha256"])
    work = Path("/kaggle/working")
    with (work / "install.log").open("x") as log:
        for command in [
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
                *[key + "==" + value for key, value in plan["packages"].items()],
            ],
        ]:
            subprocess.run(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=min(900, max(1, deadline - time.monotonic())),
            )
    from v20_g1_evaluate import evaluation_rows, sha, verify_fit_checkpoint
    from v20_model_download import download_model

    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 1200, time.monotonic() + 900))
    verify_fit_checkpoint(training, base, spec)
    for mode in ("gold", "audio"):
        evaluation_rows(stage / "g1-evaluation", mode, spec)
    (work / "g1-spec.json").write_bytes((stage / "spec.json").read_bytes())
    (work / "input-provenance.json").write_text(
        json.dumps(
            {
                "job": plan["job"],
                "parent_job": spec["job"],
                "plan_sha256": sha(args.plan),
                "file_pins": plan["pins"],
                "spec_sha256": sha(stage / "spec.json"),
                "training": False,
                "evaluation_labels_uploaded": False,
                "final_states_uploaded": False,
                "single_gpu_per_process": True,
                "watchdog_seconds": 50,
            },
            indent=2,
        )
        + "\n"
    )
    processes, logs = [], []
    try:
        for gpu, panel, command in commands(stage, training, base, asr, work):
            log = (work / (panel + ".log")).open("x")
            logs.append(log)
            env = dict(
                os.environ,
                CUDA_VISIBLE_DEVICES=gpu,
                PYTHONPATH=str(stage / "scripts") + os.pathsep + str(stage / "src"),
                HF_HUB_OFFLINE="1",
                TRANSFORMERS_OFFLINE="1",
                TOKENIZERS_PARALLELISM="false",
                PYTHONDONTWRITEBYTECODE="1",
            )
            processes.append(
                subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT)
            )
        codes = [p.wait(timeout=max(1, deadline - time.monotonic())) for p in processes]
        if any(codes):
            raise RuntimeError("Retain panel logs and partial measurements")
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        for log in logs:
            log.close()


if __name__ == "__main__":
    main()
