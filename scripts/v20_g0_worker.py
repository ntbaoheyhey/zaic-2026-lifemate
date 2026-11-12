"""Prepare a private fit input; retain G1 epochs or measure both G0 T4 shards."""

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def validate_budget(plan):
    """Permit zero training only for the bounded, explicit v21 probe recovery."""
    phase = plan.get("phase", "G0")
    if phase not in {"G0", "G1", "G3"}:
        raise ValueError("Unknown fit phase")
    if "probe_recovery" in plan:
        contract = plan["probe_recovery"]
        if (
            phase != "G1"
            or plan.get("authorization") != "USER-APPROVED v21"
            or plan.get("training") is not False
            or plan.get("training_seconds") != 0
            or type(plan.get("hard_wall_seconds")) is not int
            or not 0 < plan["hard_wall_seconds"] <= 3600
            or not isinstance(contract, dict)
            or contract.get("training") is not False
            or not contract.get("parent_job")
            or "continuation" in plan
        ):
            raise ValueError("Require a bounded inference-only v21 probe recovery")
    elif phase in {"G1", "G3"} and not (
        0 < plan["hard_wall_seconds"] <= 43200 and 0 < plan["training_seconds"] <= 39600
    ):
        raise ValueError("Fit exceeds the registered training or wall budget")
    return phase


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    phase = validate_budget(plan)
    started = time.monotonic()
    deadline = started + plan["hard_wall_seconds"] - 100
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    work = Path("/kaggle/working")
    for name, value in plan["files"].items():
        content = base64.b64decode(value)
        if hashlib.sha256(content).hexdigest() != plan["pins"][name]:
            raise ValueError("Embedded input changed")
        path = stage / name
        if not path.resolve().is_relative_to(stage):
            raise ValueError("Input path escapes staging directory")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    if phase in {"G1", "G3"} or plan.get("initiative") in {"I13", "I17"}:
        sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
        from v20_train_core import fit_recipe

        config = json.loads((stage / "bundle/config.json").read_text())
        if phase in {"G1", "G3"} and config["variant"] != phase:
            raise ValueError("Worker phase and fit configuration differ")
        if plan.get("initiative") in {"I13", "I17"} and (
            config.get("initiative") != plan["initiative"]
            or plan["hard_wall_seconds"] != config["hard_wall_seconds"]
        ):
            raise ValueError("Initiative plan and registered budget differ")
        fit_recipe(
            config,
            [
                json.loads(line)
                for line in (stage / "bundle/messages.jsonl").read_text().splitlines()
            ],
        )
        if phase == "G3" and config.get("authorization") in {
            "USER-APPROVED v20.10",
            "USER-APPROVED v21",
        }:
            if config.get("authorization") == "USER-APPROVED v21":
                from v21_g3_lite import validate_start
            else:
                from v2010_g3 import validate_start

            validate_start(plan, config)
        if config.get("initiative") == "I18":
            from v2010_tail import validate_start

            validate_start(plan, config)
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
            timeout=120,
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--only-binary=:all:",
                *[k + "==" + v for k, v in plan["packages"].items()],
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=900,
        )
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    from transformers import AutoTokenizer
    from v20_model_download import download_model

    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 1800, time.monotonic() + 900))
    tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True)
    if (
        hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
        != plan["template_sha256"]
    ):
        raise ValueError("Pinned model native template differs from CPU preparation")
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    from v20_train_core import compact_json_template, render_trajectory

    bundle = stage / "bundle"
    config = json.loads((bundle / "config.json").read_text())
    if config.get("authorization") in {"USER-APPROVED v20.10", "USER-APPROVED v21"}:
        os.environ["CUDA_VISIBLE_DEVICES"] = "0"
    if config.get("compact_json", False):
        tokenizer.chat_template = compact_json_template(tokenizer.chat_template)
        if (
            hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
            != config["effective_template_sha256"]
        ):
            raise ValueError("Compacted native template differs from CPU preparation")
        # All later training/evaluation processes load this same pinned template.
        tokenizer.save_pretrained(base)
    rows = [
        json.loads(line)
        for line in (bundle / "messages.jsonl").read_text().splitlines()
    ]
    rendered = []
    for row in rows:
        if config.get("initiative") == "I17":
            from v2010_preference import render_pair

            rendered.append(render_pair(row, tokenizer))
            continue
        tokens = render_trajectory(
            row["messages"],
            row["tools"],
            tokenizer,
            supervision=config.get("supervision", "all"),
        )
        rendered.append(
            {
                "id": row["id"],
                "first_current_message": row["first_current_message"],
                **{
                    k: row[k]
                    for k in ("parent_id", "kind", "function_masked")
                    if k in row
                },
                **{k: tokens[k] for k in ("input_ids", "labels", "spans")},
            }
        )
    (bundle / "training.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in rendered)
    )
    (work / "input-provenance.json").write_text(
        json.dumps(
            {
                "job": plan["job"],
                "model": plan["model"],
                "file_pins": plan["pins"],
                "base_pins": {
                    str(p.relative_to(base)): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in base.iterdir()
                    if p.is_file()
                },
                "plan_sha256": hashlib.sha256(args.plan.read_bytes()).hexdigest(),
                "train_sources": len(rendered),
                "max_tokens": max(len(r["input_ids"]) for r in rendered),
                "supervision": config.get("supervision", "all"),
                "effective_template_sha256": hashlib.sha256(
                    tokenizer.chat_template.encode()
                ).hexdigest(),
                "evaluation_labels_uploaded": False,
                "final_states_uploaded": False,
                "speed_scope": (
                    "Final G3 training; H150/A152 are included, public acceptance pending"
                    if phase == "G3"
                    else "Training only; every G1 epoch still needs H150/A152 evaluation"
                    if phase == "G1"
                    else "A152 gold text, LLM/controller only; audio end-to-end speed remains unmeasured"
                ),
            },
            indent=2,
        )
    )
    env = dict(
        os.environ,
        PYTHONPATH=str(stage / "scripts") + os.pathsep + str(stage / "src"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        PYTHONDONTWRITEBYTECODE="1",
    )
    if config.get("initiative") == "I17":
        from v2010_preference_runtime import run

        run(stage, work, plan, deadline, env)
        return
    if config.get("authorization") in {"USER-APPROVED v20.10", "USER-APPROVED v21"}:
        from v2010_runtime import run

        run(stage, work, plan, deadline, env)
        return
    if phase == "G3":
        from v208_g3_fit import run

        (work / "approved-plan.json").write_bytes(args.plan.read_bytes())
        run(stage, work, plan, deadline, env)
        return
    if config.get("initiative") == "I13":
        from v208_lr_pilot import run_pilot

        run_pilot(stage, work, plan, deadline, env)
        return
    if config.get("authorization") == "USER-APPROVED v20.8":
        from v208_fit import run_epochs

        (work / "approved-plan.json").write_bytes(args.plan.read_bytes())
        run_epochs(stage, work, plan, deadline, env)
        return
    script = stage / "scripts/v20_g0_cuda.py"
    ddp = config.get("parallelism") == "ddp2"
    if ddp and not (
        (
            phase == "G0"
            and config.get("initiative") == "I04"
            and 0 < plan["hard_wall_seconds"] <= 9000
            or phase == "G1"
            and config.get("variant") == "G1"
            and 0 < plan["hard_wall_seconds"] <= 43200
        )
        and config["hard_wall_seconds"] == plan["hard_wall_seconds"]
    ):
        raise ValueError("Two-replica fit exceeds its registered scope or cap")
    training_seconds = (
        min(plan["training_seconds"], deadline - time.monotonic() - 120)
        if phase == "G1"
        else min(6400, deadline - time.monotonic() - 2400)
        if ddp
        else min(3000, deadline - time.monotonic() - 1800)
    )
    if training_seconds < 120:
        raise RuntimeError("Setup consumed the bounded training budget")
    train_command = (
        [
            sys.executable,
            "-m",
            "torch.distributed.run",
            "--standalone",
            "--nnodes=1",
            "--nproc-per-node=2",
            "--max-restarts=0",
            str(stage / "scripts/v20_ddp_cuda.py"),
        ]
        if ddp
        else [sys.executable, str(script), "train"]
    )
    with (work / "training.log").open("x") as log:
        subprocess.run(
            train_command
            + [
                "--bundle",
                str(bundle),
                "--base",
                str(base),
                "--output",
                str(work / "fit"),
                "--seconds",
                str(training_seconds),
            ],
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=training_seconds + 60,
        )
    if phase == "G1":
        (work / "training-complete.json").write_text(
            json.dumps(
                {
                    "job": plan["job"],
                    "epoch_checkpoints": [
                        str(p.relative_to(work))
                        for p in sorted((work / "fit").glob("epoch-*/progress.json"))
                    ],
                    "evaluation_required": ["H150 gold", "A152 audio"],
                    "g1_gate_passed": False,
                },
                indent=2,
            )
            + "\n"
        )
        return
    processes, logs = [], []
    try:
        for shard in (0, 1):
            log = (work / f"evaluation-{shard}.log").open("x")
            logs.append(log)
            processes.append(
                subprocess.Popen(
                    [
                        sys.executable,
                        str(script),
                        "evaluate",
                        "--bundle",
                        str(bundle),
                        "--base",
                        str(base),
                        "--adapter",
                        str(work / "fit/adapter"),
                        "--output",
                        str(work / f"shard-{shard}"),
                        "--shard",
                        str(shard),
                    ],
                    env=dict(env, CUDA_VISIBLE_DEVICES=str(shard)),
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
            )
        codes = [p.wait(timeout=max(1, deadline - time.monotonic())) for p in processes]
        if any(codes):
            raise RuntimeError(
                "Evaluation incomplete; preserve all completed measurements"
            )
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for log in logs:
            log.close()


if __name__ == "__main__":
    main()
