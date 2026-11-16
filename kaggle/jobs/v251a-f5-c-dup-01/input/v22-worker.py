"""Set up one v22 notebook with training on GPU 0 and evaluation on GPU 1."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


def run_deadline(plan):
    """Translate the remaining calendar window to a monotonic worker deadline."""
    seconds = plan["hard_wall_seconds"]
    if plan.get("finish_by"):
        finish = datetime.fromisoformat(plan["finish_by"])
        if finish.tzinfo is None:
            raise ValueError("A finish_by deadline requires a timezone")
        seconds = min(seconds, finish.timestamp() - time.time())
    if seconds <= 100:
        raise ValueError("Calendar deadline expired before worker setup")
    return time.monotonic() + seconds - 100


def run(plan):
    deadline = run_deadline(plan)
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    for name, encoded in plan["files"].items():
        path = (stage / name).resolve()
        content = base64.b64decode(encoded, validate=True)
        if (
            not path.is_relative_to(stage)
            or hashlib.sha256(content).hexdigest() != plan["pins"][name]
        ):
            raise ValueError("Sealed input changed or escapes staging")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    from v208_g1_eval_worker import locate_training, stage_asr

    from lifemate.run_io import atomic_json

    output = Path("/kaggle/working")
    work = output / "fit"
    work.mkdir()
    with (output / "install.log").open("w") as log:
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
                *[k + "==" + v for k, v in plan["packages"].items()],
            ],
        ]:
            subprocess.run(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=min(900, max(1, deadline - time.monotonic())),
            )
    from v20_g1_evaluate import verify_fit_checkpoint
    from v20_model_download import download_model
    from v22_resume import locate_resume

    spec = plan["init_spec"]
    parent = locate_training(
        Path("/kaggle/input"), spec, flat_destination=stage / "initializer"
    )
    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 1200, time.monotonic() + 900))
    adapter, _ = verify_fit_checkpoint(parent, base, spec)
    config = plan["config"]
    asr = stage_asr(
        Path("/kaggle/input"), stage / "asr", config["evaluation_spec"]["asr_sha256"]
    )
    config.update(
        base=str(base),
        init_adapter=str(adapter),
        asr_model=str(asr),
        evaluation_bundle=str(stage / "g1-evaluation"),
        scoring_rows=str(stage / "scoring/gold.jsonl"),
        pools={name: str(stage / path) for name, path in config["pools"].items()},
    )
    if config.get("synth_hold_bundle"):
        config["synth_hold_bundle"] = str(stage / config["synth_hold_bundle"])
    atomic_json(
        work / "input-provenance.json",
        {
            "job": plan["job"],
            "base_pins": spec["base_sha256"],
            "file_pins": plan["pins"],
            "pool_pins": config["pool_pins"],
            "arm": config["arm"],
            "training": True,
            "evaluation_labels_private_scoring_only": True,
        },
    )
    config_path = stage / "config.json"
    atomic_json(config_path, config)
    env = dict(
        os.environ,
        PYTHONPATH=str(stage / "scripts") + os.pathsep + str(stage / "src"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        PYTHONDONTWRITEBYTECODE="1",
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
    wave = config.get("wave_pilot")
    if wave and (not resume or plan["hard_wall_seconds"] > 32400):
        raise ValueError("A v24 wave requires its exact parent and at most nine hours")
    evaluator_command = [
        sys.executable,
        str(stage / "scripts/v22_evaluate.py"),
        "monitor",
    ]
    if wave:
        evaluator_command = [
            sys.executable,
            str(stage / "scripts/v24_wave.py"),
            "--parent",
            str(resume),
        ]
    evaluator_log = (output / "evaluation.log").open("w")
    evaluator = subprocess.Popen(
        [
            *evaluator_command,
            "--config",
            str(config_path),
            "--work",
            str(work),
            "--seconds",
            # The monitor must stop its panel process group and write its receipt
            # before this supervisor's wait expires at the same hard deadline.
            str(max(1, deadline - time.monotonic() - 30)),
        ],
        env=dict(env, CUDA_VISIBLE_DEVICES="1"),
        stdout=evaluator_log,
        stderr=subprocess.STDOUT,
    )
    try:
        counts = (
            [48, 24] if plan["smoke"] else [plan.get("pilot", {}).get("max_sources")]
        )
        if wave:
            counts = [wave["sources"], wave["total_sources"] - wave["sources"]]
        for index, count in enumerate(counts):
            if count == 0:
                break
            command = [
                sys.executable,
                str(stage / "scripts/v22_training.py"),
                "--config",
                str(config_path),
                "--base",
                str(base),
                "--work",
                str(work),
                "--seconds",
                str(max(1, deadline - time.monotonic() - 300)),
            ]
            if resume:
                command += ["--resume", str(resume)]
            if count is not None:
                command += ["--max-sources", str(count)]
            with (output / f"training-{index}.log").open("w") as log:
                subprocess.run(
                    command,
                    env=dict(
                        env,
                        CUDA_VISIBLE_DEVICES="0",
                        PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True",
                    ),
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    check=True,
                    timeout=max(1, deadline - time.monotonic() - 200),
                )
            latest = json.loads((work / "latest.json").read_text())
            resume = work / "checkpoints" / latest["checkpoint"]
            if wave and index == 0:
                from v24_wave import wait_for_pilot

                if latest["sources_seen"] != wave["parent_sources"] + wave["sources"]:
                    atomic_json(
                        work / "pilot-verdict.json",
                        {
                            "status": "INCOMPLETE",
                            "value": None,
                            "reason": "pilot-source-limit-not-reached",
                            "checkpoint": latest["checkpoint"],
                        },
                    )
                    break
                decision = wait_for_pilot(
                    config, work, latest["checkpoint"], deadline - 300
                )
                if decision["value"] != "pass":
                    break
            if plan["smoke"]:
                expected = 48 if index == 0 else 72
                if (
                    latest["sources_seen"] != expected
                    or latest["cursor"] != expected
                    or latest["epoch"] != 0
                ):
                    raise ValueError(
                        "Smoke resume did not preserve its exact source cursor"
                    )
        atomic_json(work / "training-finished.json", latest)
        evaluator.wait(timeout=max(1, deadline - time.monotonic()))
        if plan["smoke"]:
            actual_sources = [
                source
                for path in sorted(work.glob("training-from-*.jsonl"))
                for row in (json.loads(line) for line in path.read_text().splitlines())
                for source in row["sources"]
            ]
            if actual_sources != config["smoke_expected_sources"]:
                raise ValueError("Resumed training repeated or skipped a source")
            required = [
                work / "evaluation" / f"c{n:08d}" / (panel + ".summary.json")
                for n in (48, 72)
                for panel in ("H20", "A152", "H150")
            ]
            if not all(
                path.exists() and json.loads(path.read_text())["complete"]
                for path in required
            ):
                raise ValueError(
                    "Smoke requires both checkpoints and all evaluation files"
                )
            atomic_json(
                output / "smoke.json",
                {
                    "passed": True,
                    "first_sources": 48,
                    "resumed_sources": 24,
                    "cursor": latest,
                    "panels": [str(p.relative_to(output)) for p in required],
                },
            )
    finally:
        if evaluator.poll() is None:
            evaluator.terminate()
            try:
                evaluator.wait(timeout=5)
            except subprocess.TimeoutExpired:
                evaluator.kill()
                evaluator.wait()
        evaluator_log.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    run(json.loads(args.plan.read_text()))


if __name__ == "__main__":
    main()
