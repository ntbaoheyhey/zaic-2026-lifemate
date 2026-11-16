"""Run the original A152 audio panel, split by ordinal, on two independent GPUs."""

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


def validate(plan):
    if (
        plan.get("authorization") != "USER-APPROVED v26-A A3"
        or plan.get("training") is not False
        or plan.get("promotion") is not False
        or plan.get("samples") != 152
        or plan.get("hard_wall_seconds") != 5400
        or plan.get("evaluation_labels_uploaded") is not False
        or plan.get("final_states_uploaded") is not False
        or set(plan["files"]) != set(plan["pins"])
        or any("scoring" in n or n.startswith("pools/") for n in plan["files"])
    ):
        raise ValueError("Require a sealed label-free v26 A152 measurement")
    for name, encoded in plan["files"].items():
        if (
            Path(name).is_absolute()
            or ".." in Path(name).parts
            or hashlib.sha256(base64.b64decode(encoded, validate=True)).hexdigest()
            != plan["pins"][name]
        ):
            raise ValueError("A152 input changed or escaped its staging root")


def evaluate(config, index):
    from submission_entrypoint import runtime_config
    from submission_runtime import HardWatchdog, run_guarded_samples
    from v20_g1_evaluate import evaluation_rows, verify_fit_checkpoint
    from v21_offline_guard import install
    from v22_asr_task_eval import PairedASRSample, conservative_count

    from lifemate.run_io import RunStore

    install()
    config = json.loads(Path(config).read_text())
    spec = config["spec"]
    verify_fit_checkpoint(Path(config["training"]), Path(config["base"]), spec)
    rows, manifest = evaluation_rows(config["bundle"], "audio", spec)
    rows = rows[index * 76 : (index + 1) * 76]
    if index not in (0, 1) or len(rows) != 76:
        raise ValueError("Require one exact ordinal half of A152")
    llm = max(conservative_count(config["base"]), 4_411_424_256)
    if llm >= 5_000_000_000 or llm + conservative_count(config["asr"]) >= 6_000_000_000:
        raise ValueError("Parameter limits exceeded")
    runtime = runtime_config(
        {**spec["controller"], "timeout": 50}, measurement_budget=True
    )
    settings = {
        "root": str(Path(config["bundle"]) / "data"),
        "split": "train",
        "model": config["base"],
        "training": config["training"],
        "fit_spec": spec,
        "config": runtime,
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "fewshot": None,
        "initial_state_hashes": manifest["initial_state_hashes"],
        "asr_model": config["asr"],
        "asr_kind": "whisper",
    }
    if "soup" in spec:
        from v23_soup import second_spec

        verify_fit_checkpoint(Path(config["soup_training"]), Path(config["base"]), second_spec(spec))
        settings["soup_training"] = config["soup_training"]
    output = Path(config["output"]) / f"p{index}" / "A152.jsonl"
    output.parent.mkdir(parents=True, exist_ok=True)
    watchdog = HardWatchdog(
        PairedASRSample, settings, seconds=50, startup=1200, measurement_budget=True
    )
    with RunStore(
        output,
        {
            "panel": "A152",
            "samples": 76,
            "index": index,
            "watchdog_seconds": 50,
            "status": "running",
        },
        [r["id"] for r in rows],
        resume=False,
    ) as store:
        run_guarded_samples(rows, store, watchdog, output.with_suffix(".watchdog"))
        store.update_metadata(
            {"status": "complete", "model_load_seconds": watchdog.load_seconds}
        )


def run(path):
    plan = json.loads(Path(path).read_text())
    validate(plan)
    deadline = time.monotonic() + plan["hard_wall_seconds"] - 100
    stage, output = Path("/kaggle/temp") / plan["job"], Path("/kaggle/working")
    stage.mkdir(parents=True, exist_ok=False)
    for name, encoded in plan["files"].items():
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(base64.b64decode(encoded, validate=True))
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    from v20_model_download import download_model
    from v208_g1_eval_worker import locate_training, stage_asr
    from v208_public import require_reference
    from v208_public_worker import run_commands

    from lifemate.run_io import atomic_json

    reference = json.loads((stage / "reference.json").read_text())
    spec = require_reference(reference, stage / "spec.json", stage)
    if reference["model"] != plan["model"] or reference["packages"] != plan["packages"]:
        raise ValueError("Dependencies differ from the frozen public contract")
    with (output / "install.log").open("x") as log:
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
            [sys.executable, "-m", "pip", "install", "--only-binary=:all:"]
            + [k + "==" + v for k, v in plan["packages"].items()],
        ):
            subprocess.run(
                command,
                check=True,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=min(900, max(1, deadline - time.monotonic())),
            )
    training = locate_training("/kaggle/input", spec, flat_destination=stage / "parent")
    asr = stage_asr("/kaggle/input", stage / "asr", spec["asr_sha256"])
    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 1200, time.monotonic() + 900))
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True)
    if (
        hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
        != reference["template_sha256"]
    ):
        raise ValueError("Pinned native template changed")
    config = {
        "training": str(training),
        "base": str(base),
        "asr": str(asr),
        "bundle": str(stage / "g1-evaluation"),
        "output": str(output),
        "spec": spec,
    }
    if "soup" in spec:
        from v23_soup import second_spec

        config["soup_training"] = str(locate_training(
            "/kaggle/input", second_spec(spec), flat_destination=stage / "soup-parent"
        ))
    atomic_json(stage / "config.json", config)
    atomic_json(
        output / "input-provenance.json",
        {
            "job": plan["job"],
            "pins": plan["pins"],
            "spec": spec,
            "v26_flags": plan["v26_flags"],
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
        },
    )
    env = dict(
        os.environ,
        PYTHONPATH=str(stage / "scripts") + os.pathsep + str(stage / "src"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
    )
    commands = [
        (
            i,
            [
                sys.executable,
                str(stage / "scripts/v26a_a152_worker.py"),
                "--config",
                str(stage / "config.json"),
                "--index",
                str(i),
            ],
            output / f"p{i}" / "A152.log",
        )
        for i in (0, 1)
    ]
    run_commands(commands, deadline, env)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", type=Path)
    p.add_argument("--config", type=Path)
    p.add_argument("--index", type=int, choices=(0, 1))
    args = p.parse_args()
    if args.plan and args.config is None:
        run(args.plan)
    elif args.config and args.plan is None and args.index is not None:
        evaluate(args.config, args.index)
    else:
        p.error("Use --plan or --config with --index")


if __name__ == "__main__":
    main()
