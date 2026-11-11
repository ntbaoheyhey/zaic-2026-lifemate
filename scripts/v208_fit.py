"""v20.8 single-GPU fit curves and a local-scored epoch-one G1 handoff."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from lifemate.run_io import atomic_json

AUTHORIZATION = "USER-APPROVED v20.8"


def approved_recipe(config, rows):
    arm = config.get("fit_arm")
    caps = {"F1": 21600, "F2": 14400, "G1-B": 43200}
    epochs = {"F1": 10, "F2": 5, "G1-B": 3}
    if arm not in caps or config.get("authorization") != AUTHORIZATION:
        raise ValueError("Unknown v20.8 authorization or arm")
    if (
        config.get("parallelism") != "single"
        or config.get("supervision") != "all"
        or config.get("compact_json") is not False
        or config.get("model", {}).get("base_model") != "Qwen/Qwen3-4B-Instruct-2507"
    ):
        raise ValueError(
            "v20.8 requires dense B, single GPU and standard all-turn JSON"
        )
    if (
        config.get("epochs") != epochs[arm]
        or not 0 < config.get("hard_wall_seconds", 0) <= caps[arm]
    ):
        raise ValueError("v20.8 epoch schedule or attempt cap changed")
    if config.get("learning_rate") not in (2e-4, 4e-4):
        from v208_lr_full import validate_support

        validate_support(config)
    if type(config.get("lora_input_autocast", False)) is not bool:
        raise ValueError("LoRA input autocast must be an explicit boolean")
    ids = [row["id"] for row in rows]
    if len(ids) != len(set(ids)) or sorted(ids) != sorted(config["source_ids"]):
        raise ValueError("Frozen source coverage changed")
    excluded = set(config["excluded_ancestry"])
    if any(row["id"] in excluded or row.get("parent_id") in excluded for row in rows):
        raise ValueError("Held-out ancestry entered fitting")
    if arm in ("F1", "F2"):
        if config.get("variant") != "G0-B" or len(rows) != 100:
            raise ValueError("Fit curve requires the original 100-source B panel")
    elif config.get("variant") != "G1" or config.get("epoch_one_gate") != {
        "h150_minimum": 45,
        "a152_execution_errors_maximum": 0,
        "scoring": "local-only",
        "stop_after_epoch": 1,
    }:
        raise ValueError("G1 must stop for the local epoch-one continuation decision")
    return {
        "epochs": epochs[arm],
        "stop_loss": None if arm == "G1-B" else 0.05,
        "epoch_checkpoints": arm == "G1-B",
    }


def epoch_one_gate(h150, a152):
    if not h150["complete"] or not a152["complete"]:
        return "INCOMPLETE_STOP"
    return "STOP" if h150["score"] < 45 or a152["execution_errors"] else "CONTINUE"


def bounded(command, log, env, deadline):
    if deadline <= time.monotonic():
        raise TimeoutError("Attempt deadline reached")
    with Path(log).open("x") as stream:
        subprocess.run(
            command,
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=max(1, deadline - time.monotonic()),
        )


def run_epochs(stage, work, plan, deadline, env):
    bundle, base = stage / "bundle", stage / "base"
    cfg = json.loads((bundle / "config.json").read_text())
    arm = cfg["fit_arm"]
    env = dict(env, CUDA_VISIBLE_DEVICES="0")
    if cfg.get("lora_input_autocast", False):
        # G1-B01 exhausted a large FP32 LoRA cast with 1.15 GiB fragmented.
        env["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
    script = stage / "scripts/v20_g0_cuda.py"
    curve = []
    previous = None
    start_epoch = 1
    last_epoch = 1 if arm == "G1-B" else cfg["epochs"]
    if "continuation" in plan:
        from v208_continue import locate_parent

        if arm != "G1-B":
            raise ValueError("Only G1 supports the epoch-one continuation contract")
        provenance = json.loads((work / "input-provenance.json").read_text())
        if provenance["base_pins"] != plan["continuation"]["base_sha256"]:
            raise ValueError("Continuation base differs from the evaluated parent")
        previous = locate_parent(Path("/kaggle/input"), plan)
        start_epoch = 2
        last_epoch = cfg["epochs"]
    for epoch in range(start_epoch, last_epoch + 1):
        # Reserve the full 30-second watchdog for all final rollout inputs,
        # plus model startup/serialization. Training never consumes this reserve.
        reserve = 10800 if arm == "G1-B" else 5400
        seconds = deadline - time.monotonic() - reserve
        if seconds < 120:
            if arm == "G1-B" and epoch > start_epoch:
                atomic_json(
                    work / "continuation-finished.json",
                    {"last_epoch": epoch - 1, "reason": "remaining-budget"},
                )
                return
            raise RuntimeError("Setup left insufficient training and evaluation time")
        cfg.pop("resume_directory", None)
        if previous is not None:
            cfg["resume_directory"] = str(previous)
        (bundle / "config.json").write_text(json.dumps(cfg))
        epoch_work = work if epoch == 1 else work / f"epoch-{epoch:03d}"
        fit = (
            epoch_work / "fit" if arm == "G1-B" else work / f"epoch-{epoch:03d}" / "fit"
        )
        fit.parent.mkdir(parents=True, exist_ok=True)
        bounded(
            [
                sys.executable,
                str(script),
                "train",
                "--bundle",
                str(bundle),
                "--base",
                str(base),
                "--output",
                str(fit),
                "--seconds",
                str(seconds),
            ],
            fit.parent / f"training-{epoch:03d}.log",
            env,
            min(deadline - reserve + 60, deadline),
        )
        record = json.loads((fit / "training.json").read_text())
        info = record["epochs"][-1]
        complete = info["sources"] == len(cfg["source_ids"])
        if arm == "G1-B":
            if epoch_work != work:
                for name in ("approved-plan.json", "input-provenance.json"):
                    (epoch_work / name).write_bytes((work / name).read_bytes())
            evaluate_g1(stage, epoch_work, plan, deadline, env, complete, epoch)
            if epoch > 1:
                atomic_json(
                    epoch_work / "epoch-result.json",
                    {
                        "epoch": epoch,
                        "epoch_complete": complete,
                        "locally_scored": False,
                    },
                )
                if not complete:
                    return
                previous = fit
                continue
            atomic_json(
                work / "continuation-required.json",
                {
                    "state": "AWAIT_LOCAL_EPOCH_ONE_GATE"
                    if complete
                    else "INCOMPLETE_EPOCH",
                    "epoch": epoch,
                    "epoch_complete": complete,
                    "rule": cfg["epoch_one_gate"],
                    "training_continued": False,
                    "original_attempt_cap_seconds": cfg["hard_wall_seconds"],
                    "optimizer_retained": True,
                },
            )
            return
        final = (
            epoch == cfg["epochs"]
            or not complete
            or info["mean_train_loss"] < 0.05
            or deadline - time.monotonic() < reserve + record["seconds"] + 900
        )
        full = final or epoch in (4, 7)
        evaluation = fit.parent / "evaluation"
        bounded(
            [
                sys.executable,
                str(stage / "scripts/v208_fit.py"),
                "evaluate-fit",
                "--bundle",
                str(bundle),
                "--base",
                str(base),
                "--adapter",
                str(fit / "adapter"),
                "--output",
                str(evaluation),
            ]
            + (["--full"] if full else []),
            fit.parent / "evaluation.log",
            env,
            deadline,
        )
        metric = summarize_teacher(evaluation / "teacher-forced.traces.jsonl")
        curve.append(
            {
                "epoch": epoch,
                "complete_epoch": complete,
                **info,
                "teacher": metric,
                "rollout_requested": full,
                "training_seconds": record["seconds"],
            }
        )
        atomic_json(work / "fit-curve.json", {"arm": arm, "epochs": curve})
        print(json.dumps({"event": "epoch-evaluated", **curve[-1]}), flush=True)
        if final:
            break
        previous = fit


def summarize_teacher(path):
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
    spans = [span for row in rows for span in row.get("teacher_forced", [])]
    correct = sum(bool(s["exact_action"]) for s in spans)
    return {
        "sources": len(rows),
        "targets": len(spans),
        "correct": correct,
        "exact_percent": 100 * correct / len(spans) if spans else None,
        "complete": len(rows) == 100 and len(spans) == 501,
    }


def evaluate_g1(stage, work, plan, deadline, env, complete, epoch=1):
    from v20_g1_evaluate import sha, verify_files
    from v20_prepare_g1_eval_spec import prepare

    asr_config = json.loads((stage / "bundle/asr-manifest.json").read_text())
    asr = stage / "asr"
    asr.mkdir(exist_ok=True)
    for name, expected in asr_config["files_sha256"].items():
        target = asr / name
        if target.exists() and sha(target) == expected:
            continue
        candidates = [
            p
            for p in Path("/kaggle/input").rglob(name)
            if p.is_file() and sha(p) == expected
        ]
        if not candidates:
            raise ValueError("Missing pinned ASR2 artifact: " + name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to(candidates[0].resolve())
    verify_files(asr, asr_config["files_sha256"], linked_root="/kaggle/input")
    plan_path = stage / "approved-plan.json"
    # Preserve original serialized plan bytes for the provenance check.
    plan_path.write_bytes((work / "approved-plan.json").read_bytes())
    spec = work / f"epoch-{epoch:03d}-spec.json"
    prepare(
        work,
        plan_path,
        f"epoch-{epoch:03d}" if complete else "adapter",
        stage / "g1-evaluation",
        stage / "bundle/asr-manifest.json",
        1.0,
        spec,
        inference_transform=plan.get(
            "inference_transform",
            plan.get("continuation", {}).get("inference_transform", "unmerged"),
        ),
    )
    for mode, panel in (("gold", "H150"), ("audio", "A152")):
        bounded(
            [
                sys.executable,
                str(stage / "scripts/v20_g1_evaluate.py"),
                "--bundle",
                str(stage / "g1-evaluation"),
                "--training",
                str(work),
                "--base",
                str(stage / "base"),
                "--spec",
                str(spec),
                "--asr-model",
                str(asr),
                "--mode",
                mode,
                "--output",
                str(work / (panel + ".jsonl")),
            ],
            work / (panel + ".log"),
            env,
            deadline,
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["evaluate-fit"])
    for name in ("bundle", "base", "adapter", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--full", action="store_true")
    a = p.parse_args()
    from v20_g0_cuda import evaluate

    evaluate(
        a.bundle,
        a.base,
        a.adapter,
        a.output,
        0,
        num_shards=1,
        panels=["teacher-forced", "train100", "h50"] if a.full else ["teacher-forced"],
    )


if __name__ == "__main__":
    main()
