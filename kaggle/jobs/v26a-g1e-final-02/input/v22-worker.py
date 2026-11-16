"""Run a G1 segment, then emit label-free A152 predictions for local gating."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path


def validate(plan):
    config, review = plan["config"], plan["g1_review"]
    arm = config["arm"]
    if (
        plan["authorization"] != "USER-APPROVED v26-A A3"
        or plan["training"] is not True
        or plan["promotion"] is not False
        or plan["mode"] not in {"pilot", "mid", "continuation"}
        or review["verdict"] != "GO"
        or review["arm"] != config["arm_name"]
        or review["training_sha256"] != config["pool_pins"]["G1_MIX"]
        or plan.get("evaluation_labels_uploaded") is not False
        or plan.get("final_states_uploaded") is not False
        or arm["epochs"] != 1
        or arm["learning_rate"] != 1.25e-5
        or arm["time_cap_hours"] != 14
        or config.get("strict_nonfinite_gradients") is not True
        or type(config.get("activation_cpu_offload", False)) is not bool
        or config["evaluation_spec"]["alpha"] != 1
        or config["evaluation_spec"]["controller"].get("date_table") is not True
        or any(
            config["evaluation_spec"]["controller"].get(k)
            for k in ("recover_empty_search", "untranslated_fallback")
        )
        or not 0 < plan["hard_wall_seconds"] <= 14 * 3600
        or not math.isfinite(config.get("charged_seconds", 0))
        or config.get("charged_seconds", 0) < 0
        or config.get("charged_seconds", 0) + plan["hard_wall_seconds"] > 14 * 3600
        or set(plan["files"]) != set(plan["pins"])
        or config.get("pools") != {"G1_MIX": "pools/G1_MIX.jsonl"}
        or plan["pins"].get("pools/G1_MIX.jsonl") != config["pool_pins"]["G1_MIX"]
        or config.get("initial_loss_scale") != 256.0
        or config.get("checkpoint_interval") != 360
        or config.get("planned_updates") != 650
    ):
        raise ValueError("Require the exact C-approved bounded G1 training contract")
    if plan["mode"] == "pilot":
        retry = plan.get("setup_retry", plan.get("oom_retry", {}))
        oom = "oom_retry" in plan
        retry_sources_valid = (
            (
                type(retry.get("trained_sources")) is int
                and 0 <= retry["trained_sources"] < 360
                and retry.get("failure_kind") == "cuda_oom_before_first_checkpoint"
                and retry.get("restart_from_original_parent") is True
            )
            if oom
            else retry.get("trained_sources") == 0
        )
        if "setup_retry" in plan and oom:
            raise ValueError("A pilot retry must name one diagnosed failure")
        if plan.get("resume") or (
            (config.get("charged_seconds", 0) or retry or oom)
            and (
                config.get("charged_seconds", 0) <= 0
                or retry.get("charged_seconds") != config["charged_seconds"]
                or not retry_sources_valid
                or retry.get("training_sha256") != config["pool_pins"]["G1_MIX"]
                or retry.get("init_spec") != plan["init_spec"]
                or not retry.get("collection_sha256")
            )
        ):
            raise ValueError(
                "The first G1 checkpoint must start from its parent adapter"
            )
    if plan["mode"] != "pilot" and (
        not plan.get("resume")
        or plan.get("pilot_gate", {}).get("verdict") != "PASS"
        or plan.get("pilot_gate", {}).get("training_sha256")
        != config["pool_pins"]["G1_MIX"]
    ):
        raise ValueError(
            "Continuation requires the locally scored first-checkpoint gate"
        )
    if plan["mode"] == "mid" and (
        config["arm_name"] != "G1a"
        or plan.get("stop_at_sources") != 1440
        or not 0 < plan["resume"]["next_position"]["sources_seen"] < 1440
    ):
        raise ValueError(
            "The G1a mid segment must stop at its exact 1440-source checkpoint"
        )
    evaluation_reserve(plan)
    for name, encoded in plan["files"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts or "scoring" in name:
            raise ValueError(
                "Training payload path is unsafe or contains evaluation labels"
            )
        if (
            hashlib.sha256(base64.b64decode(encoded, validate=True)).hexdigest()
            != plan["pins"][name]
        ):
            raise ValueError("Training payload changed")
        if name.startswith("pools/") and name != "pools/G1_MIX.jsonl":
            raise ValueError("Only the approved arm mix may be used for training")
        if name in {"g1-evaluation/audio.jsonl", "g1-evaluation/gold.jsonl"}:
            allowed = {
                "id",
                "context",
                "history",
                "audio" if name.endswith("audio.jsonl") else "audio_text",
            }
            if any(
                set(json.loads(line)) - allowed
                for line in base64.b64decode(encoded).splitlines()
            ):
                raise ValueError("Evaluation labels must remain on the scoring host")


def evaluation_reserve(plan):
    """Only the diagnosed late G1e recovery defers its redundant local probe."""
    marker = plan.get("v27_timecap_recovery")
    if not marker and plan.get("defer_a152", False) is False:
        return 180 if plan["mode"] == "mid" else 4000
    if (
        not marker
        or plan.get("defer_a152") is not True
        or plan["job"] != "v26a-g1e-final-02"
        or plan["mode"] != "continuation"
        or plan["config"]["arm_name"] != "G1e"
        or marker.get("kind") != "finite_segment_time_cap"
        or marker.get("authorization") != "USER-APPROVED v27.6 R0 G1e recovery"
        or marker.get("parent_job") != "v26a-g1e-final-01"
        or marker.get("original_arm_cap_hours") != 14
        or marker.get("sources_seen") != 2472
        or marker.get("sources_remaining") != 128
        or plan["resume"]["parent_job"] != marker["parent_job"]
        or plan["resume"]["receipt_sha256"] != marker.get("resume_receipt_sha256")
        or plan["resume"]["next_position"] != {"epoch": 0, "cursor": 2472, "sources_seen": 2472}
        or marker.get("charged_seconds") != plan["config"].get("charged_seconds")
        or not math.isclose(marker.get("remaining_seconds", -1),
                            14 * 3600 - marker["charged_seconds"], abs_tol=0.000001)
        or not 300 < plan["hard_wall_seconds"] <= min(4113, marker["remaining_seconds"])
    ):
        raise ValueError("Deferred A152 requires the bounded exact G1e time-cap recovery")
    return 180


def segment_eligible(result, mode):
    state = result["state"]
    if (
        state.get("nonfinite_loss")
        or state.get("nonfinite_gradient")
        or result["stop"].startswith("nonfinite")
    ):
        return False
    if mode == "pilot":
        return 0 < state["sources_seen"] <= 360
    if mode == "mid":
        return (
            state["sources_seen"] == 1440 and result["stop"] == "segment-source-limit"
        )
    return result["stop"] == "epochs-complete" and state["epoch"] == 1


def training_environment(stage):
    """Retain the parent's allocator policy for variable-length G1 rows."""
    stage = Path(stage)
    return dict(
        os.environ,
        PYTHONPATH=str(stage / "scripts") + os.pathsep + str(stage / "src"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        PYTHONDONTWRITEBYTECODE="1",
        PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True",
    )


def run(plan):
    validate(plan)
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    for name, encoded in plan["files"].items():
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(base64.b64decode(encoded, validate=True))
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    from v20_g1_evaluate import verify_fit_checkpoint
    from v20_model_download import download_model
    from v22_evaluate import checkpoint_spec
    from v22_resume import locate_resume
    from v22_worker import run_deadline
    from v208_g1_eval_worker import locate_training, stage_asr
    from v208_public_worker import run_commands

    from lifemate.run_io import atomic_json

    deadline = run_deadline(plan)
    output = Path("/kaggle/working")
    work = output / "fit"
    work.mkdir()
    with (output / "install.log").open("w") as log:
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
    spec = plan["init_spec"]
    parent = locate_training(
        Path("/kaggle/input"), spec, flat_destination=stage / "initializer"
    )
    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 1800, time.monotonic() + 900))
    adapter, _ = verify_fit_checkpoint(parent, base, spec)
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True)
    if (
        hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
        != plan["template_sha256"]
    ):
        raise ValueError("G1 tokenizer chat template differs from its rendered input")
    asr = stage_asr(Path("/kaggle/input"), stage / "asr", spec["asr_sha256"])
    config = plan["config"]
    config.update(
        base=str(base),
        init_adapter=str(adapter),
        pools={k: str(stage / v) for k, v in config["pools"].items()},
    )
    atomic_json(
        work / "input-provenance.json",
        {
            "job": plan["job"],
            "base_pins": spec["base_sha256"],
            "file_pins": plan["pins"],
            "pool_pins": config["pool_pins"],
            "arm": config["arm"],
            "training": True,
            "g1_review": plan["g1_review"],
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
        },
    )
    config_path = stage / "training-config.json"
    atomic_json(config_path, config)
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
    env = training_environment(stage)
    remaining = deadline - time.monotonic() - evaluation_reserve(plan)
    if remaining <= 300:
        raise ValueError("Insufficient segment time after setup")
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
        str(remaining),
    ]
    if resume:
        command += ["--resume", str(resume)]
    start = plan.get("resume", {}).get("next_position", {}).get("sources_seen", 0)
    if plan["mode"] == "pilot":
        command += ["--max-sources", "360"]
    elif plan["mode"] == "mid":
        command += ["--max-sources", str(plan["stop_at_sources"] - start)]
    with (work / "training.log").open("w") as log:
        subprocess.run(
            command,
            env=dict(env, CUDA_VISIBLE_DEVICES="0"),
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=max(1, remaining + 30),
        )
    result = json.loads((work / f"segment-from-{start:08d}.json").read_text())
    eligible = segment_eligible(result, plan["mode"])
    atomic_json(
        work / "training-finished.json",
        {**result, "mode": plan["mode"], "eligible_for_A152": eligible},
    )
    if not eligible:
        raise ValueError(
            "G1 stopped for nonfinite arithmetic or incomplete final epoch"
        )
    checkpoint = Path(result["checkpoint"])
    selected = checkpoint_spec(config, checkpoint)
    atomic_json(output / "g1-spec.json", selected)
    if plan["mode"] == "mid" or plan.get("defer_a152", False):
        return
    evaluation = {
        "training": str(checkpoint),
        "base": str(base),
        "asr": str(asr),
        "bundle": str(stage / "g1-evaluation"),
        "output": str(output),
        "spec": selected,
    }
    evaluation_path = stage / "evaluation-config.json"
    atomic_json(evaluation_path, evaluation)
    commands = [
        (
            i,
            [
                sys.executable,
                str(stage / "scripts/v26a_a152_worker.py"),
                "--config",
                str(evaluation_path),
                "--index",
                str(i),
            ],
            output / f"p{i}" / "A152.log",
        )
        for i in (0, 1)
    ]
    run_commands(commands, deadline, env)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    run(json.loads(args.plan.read_text()))


if __name__ == "__main__":
    main()
