"""Train one bounded card segment and produce unscored checkpoint trajectories."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path


def command(args, env, log, deadline):
    """The process group includes the watchdog's model subprocess."""
    with Path(log).open("w") as stream:
        process = subprocess.Popen(
            args,
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            return process.wait(timeout=max(1, deadline - time.monotonic()))
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()


def monitor(config_path, work, seconds, cards):
    from lifemate.run_io import atomic_json

    def terminate(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, terminate)
    deadline = time.monotonic() + seconds
    stage = Path(config_path).parent
    seen = set()
    while time.monotonic() < deadline - 60:
        final = work / "training-finished.json"
        is_final = final.exists()
        latest = final if is_final else work / "latest.json"
        if not latest.exists():
            time.sleep(5)
            continue
        checkpoint = json.loads(latest.read_text())["checkpoint"]
        panels = ["A152", "H20", "SYNTH_HOLD"] if is_final else ["H20"]
        for panel in panels:
            key = (checkpoint, panel)
            if key in seen:
                continue
            target = work / "predictions" / checkpoint / cards / (panel + ".jsonl")
            target.parent.mkdir(parents=True, exist_ok=True)
            code = command(
                [
                    sys.executable,
                    str(stage / "scripts/v25_train_evaluate.py"),
                    "--config",
                    str(config_path),
                    "--checkpoint",
                    str(work / "checkpoints" / checkpoint),
                    "--destination",
                    str(target),
                    "--panel",
                    panel,
                    "--cards",
                    cards,
                ],
                os.environ.copy(),
                target.with_suffix(".log"),
                deadline - 20,
            )
            atomic_json(
                target.with_suffix(".result.json"), {"exit_code": code, "scored": False}
            )
            if code:
                raise RuntimeError("Retain incomplete label-free evaluation evidence")
            seen.add(key)
        if is_final:
            return
        time.sleep(5)
    raise TimeoutError("Label-free checkpoint evaluation exceeded its segment budget")


def nonfinite_alarm(work):
    # A loss can become nonfinite immediately after a saved checkpoint. The
    # immutable checkpoint then predates the alarm; the segment record does not.
    segments = list(Path(work).glob("segment-from-*.json"))
    if not segments:
        raise ValueError("Require the completed training segment record")
    return any(
        json.loads(path.read_text())["state"]["nonfinite_loss"] for path in segments
    )


def validate_plan(plan):
    arm = plan["config"]["arm_name"]
    if (
        arm not in {"KB", "K1", "R1"}
        or plan["authorization"] != "USER-APPROVED v25-D " + arm
        or plan["training"] is not True
        or not 0
        < plan["hard_wall_seconds"]
        <= {"KB": 41400, "K1": 28800, "R1": 21600}[arm]
        or plan["config"]["arm"].get("probe_stops_enabled") is not False
        or any("scoring" in name for name in plan["pins"])
        or (arm == "KB" and plan["config"]["arm"]["init"] != "base")
        or (
            arm in {"K1", "R1"}
            and (not plan.get("resume") or plan["config"]["arm"]["init"] == "base")
        )
    ):
        raise ValueError("Require an authorized label-free card training segment")
    reserve = plan.get("evaluation_reserve_seconds", 6000)
    if not 3600 <= reserve < plan["hard_wall_seconds"] - 900:
        raise ValueError("Reserve time for label-free checkpoint panels")
    return reserve


def run(plan):
    reserve = validate_plan(plan)
    deadline = time.monotonic() + plan["hard_wall_seconds"] - 100
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    output = Path("/kaggle/working")
    for name, encoded in plan["files"].items():
        path = (stage / name).resolve()
        payload = base64.b64decode(encoded, validate=True)
        if (
            not path.is_relative_to(stage)
            or hashlib.sha256(payload).hexdigest() != plan["pins"][name]
        ):
            raise ValueError("Sealed card training input changed or escaped its root")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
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
            output / f"install-{index}.log",
            min(deadline, time.monotonic() + 900),
        ):
            raise RuntimeError("Pinned package installation failed")
    from v20_g1_evaluate import verify_files
    from v20_model_download import download_model
    from v22_resume import locate_resume
    from v208_g1_eval_worker import stage_asr

    from lifemate.run_io import atomic_json

    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 1200, time.monotonic() + 900))
    config = plan["config"]
    verify_files(base, config["evaluation_spec"]["base_sha256"])
    asr = stage_asr(
        Path("/kaggle/input"), stage / "asr", config["evaluation_spec"]["asr_sha256"]
    )
    config.update(
        base=str(base),
        asr_model=str(asr),
        evaluation_bundle=str(stage / "g1-evaluation"),
        synth_hold_bundle=str(stage / "synth-hold"),
        pools={k: str(stage / v) for k, v in config["pools"].items()},
        tool_cards=(
            {**config["tool_cards"], "path": str(stage / config["tool_cards"]["path"])}
            if config.get("tool_cards") is not None
            else None
        ),
    )
    resume = (
        locate_resume(
            Path("/kaggle/input"),
            plan["resume"],
            config,
            flat_destination=stage / "retained-resume",
        )
        if plan.get("resume")
        else None
    )
    config_path = stage / "config.json"
    atomic_json(config_path, config)
    work = output / "fit"
    work.mkdir()
    atomic_json(
        work / "input-provenance.json",
        {
            "job": plan["job"],
            "base_pins": config["evaluation_spec"]["base_sha256"],
            "file_pins": plan["pins"],
            "pool_pins": config["pool_pins"],
            "arm": config["arm"],
            "training": True,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "tool_cards": plan["tool_cards"],
            "source_budget_receipt": plan["source_budget_receipt"],
        },
    )
    env = dict(
        os.environ,
        PYTHONPATH=str(stage / "scripts") + os.pathsep + str(stage / "src"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
    )
    monitor_args = [
        sys.executable,
        str(stage / "scripts/v25_train_worker.py"),
        "monitor",
        "--config-path",
        str(config_path),
        "--work",
        str(work),
        "--seconds",
        str(max(1, deadline - time.monotonic() - 30)),
    ]
    evaluator_log = (output / "evaluation-on.log").open("w")
    evaluator = subprocess.Popen(
        monitor_args + ["--cards", "on"],
        env=dict(env, CUDA_VISIBLE_DEVICES="1"),
        stdout=evaluator_log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    try:
        args = [
            sys.executable,
            str(stage / "scripts/v22_training.py"),
            "--config",
            str(config_path),
            "--base",
            str(base),
            "--work",
            str(work),
            "--max-sources",
            str(plan["segment_sources"]),
            "--seconds",
            str(max(1, deadline - time.monotonic() - reserve)),
        ]
        if resume:
            args += ["--resume", str(resume)]
        code = command(
            args,
            dict(
                env,
                CUDA_VISIBLE_DEVICES="0",
                PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True",
            ),
            output / "training.log",
            deadline - reserve + 300,
        )
        if code:
            raise RuntimeError("Card training failed; preserve exact last checkpoint")
        latest = json.loads((work / "latest.json").read_text())
        if nonfinite_alarm(work):
            atomic_json(
                work / "alarm.json",
                {"stop": "nonfinite-loss", "checkpoint": latest["checkpoint"]},
            )
            raise RuntimeError("Card training nonfinite-loss alarm; no continuation")
        atomic_json(work / "training-finished.json", latest)
        monitor_args[monitor_args.index("--seconds") + 1] = str(
            max(1, deadline - time.monotonic() - 30)
        )
        off_code = command(
            monitor_args + ["--cards", "off"],
            dict(env, CUDA_VISIBLE_DEVICES="0"),
            output / "evaluation-off.log",
            deadline - 10,
        )
        on_code = evaluator.wait(timeout=max(1, deadline - time.monotonic() - 5))
        if off_code or on_code:
            raise RuntimeError(
                "Final card panels incomplete; score only complete evidence on Mac"
            )
    finally:
        if evaluator.poll() is None:
            os.killpg(evaluator.pid, signal.SIGTERM)
            try:
                evaluator.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(evaluator.pid, signal.SIGKILL)
                evaluator.wait()
        evaluator_log.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path)
    sub = parser.add_subparsers(dest="mode")
    follow = sub.add_parser("monitor")
    follow.add_argument("--config-path", type=Path, required=True)
    follow.add_argument("--work", type=Path, required=True)
    follow.add_argument("--seconds", type=float, required=True)
    follow.add_argument("--cards", choices=("on", "off"), required=True)
    args = vars(parser.parse_args())
    mode, plan = args.pop("mode"), args.pop("plan")
    if mode == "monitor" and plan is None:
        monitor(**args)
    elif mode is None and plan:
        run(json.loads(plan.read_text()))
    else:
        parser.error("Use --plan or monitor")


if __name__ == "__main__":
    main()
