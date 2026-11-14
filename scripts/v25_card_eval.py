"""Paired base-model card evaluation with labels retained on the Mac only."""

from __future__ import annotations

import argparse
import base64
import copy
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path


def visible_rows(rows, ids):
    indexed = {row["id"]: row for row in rows}
    if len(set(ids)) != len(ids) or any(not sid.startswith("train_") for sid in ids):
        raise ValueError("K-P1 requires distinct fixed train held-out sources")
    result = [
        {
            key: copy.deepcopy(indexed[sid][key])
            for key in ("id", "context", "history", "audio_text")
        }
        for sid in ids
    ]
    validate_visible(result)
    return result


def validate_visible(value):
    # A tool argument named "label" is visible input (for example, an alarm
    # label). Only the sample/history schema determines which fields are gold.
    for row in value:
        if set(row) != {"id", "context", "history", "audio_text"}:
            raise ValueError("Evaluation rows must contain only visible fields")
        for turn in row["history"]:
            if set(turn) - {
                "role",
                "text",
                "audio",
                "audio_text",
                "tool_calls",
                "tool_results",
            }:
                raise ValueError("History contains a nonvisible field")


def prepare(repo, root, output, cards_path, cards_sha256):
    from v22_jobs import digest, seal

    from lifemate.tool_cards import load_tool_cards

    repo, root, output, cards_path = map(Path, (repo, root, output, cards_path))
    if output.exists():
        raise ValueError("Preserve the existing sealed K-P1 plan")
    option = {"path": str(cards_path), "sha256": cards_sha256}
    if not load_tool_cards(option):
        raise ValueError("K-P1 requires its pinned pilot cards")
    bus = repo / "outputs/handoff/v22"
    datasets = json.loads((bus / "datasets.json").read_text())
    contract = json.loads((bus / "A2B.json").read_text())["inference_contract"]
    ids = datasets["heldout_panels"]["A152"]
    if len(ids) != 152:
        raise ValueError("K-P1 requires all 152 fixed dev sources")
    raw = [
        json.loads(line)
        for line in (root / "train/train.jsonl").read_text().splitlines()
    ]
    visible = visible_rows(raw, ids)
    encoded = lambda value: (json.dumps(value, ensure_ascii=False) + "\n").encode()
    bundle = repo / "outputs/handoff/v20/g1-evaluation-input-02"
    prior = json.loads((bundle / "manifest.json").read_text())
    if set(ids) != set(prior["panels"]["A152"]):
        raise ValueError("The fixed A152 panel pins differ")
    files = {"evaluation/gold.jsonl": b"".join(encoded(row) for row in visible)}
    for name, pin in prior["files_sha256"].items():
        runtime = name.startswith("data/train/zaic_tools/")
        catalog = name == "data/train/train_tools_catalog.json"
        state = (
            name.startswith("data/train/train_environment/")
            and Path(name).parent.name in ids
        )
        if not (runtime or catalog or state):
            continue
        payload = (bundle / name).read_bytes()
        if digest(payload) != pin:
            raise ValueError("Pinned evaluation environment or runtime changed")
        files["evaluation/" + name] = payload
    manifest = {
        "ids": ids,
        "initial_state_hashes": {
            sid: prior["initial_state_hashes"][sid] for sid in ids
        },
        "files_sha256": {
            name.removeprefix("evaluation/"): digest(value)
            for name, value in files.items()
        },
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
    }
    files["evaluation/manifest.json"] = encoded(manifest)
    source = repo / contract["source_root"]
    for pattern in ("scripts/*.py", "src/lifemate/**/*.py"):
        for path in source.glob(pattern):
            files[path.relative_to(source).as_posix()] = path.read_bytes()
    code = Path(__file__).resolve().parents[1]
    overlays = [
        "src/lifemate/tool_cards.py",
        "src/lifemate/prompt_render.py",
        "src/lifemate/backends.py",
        "src/lifemate/native_agent.py",
        "src/lifemate/pipeline.py",
        "scripts/submission_entrypoint.py",
        "scripts/v25_card_eval.py",
        "scripts/v25_base_sample.py",
    ]
    for name in overlays:
        files[name] = (code / name).read_bytes()
    files["cards.json"] = cards_path.read_bytes()
    model_plan = json.loads(
        (
            repo / "outputs/kaggle/v23a-f5syn-pilot-continue-01/launch/plan.local.json"
        ).read_text()
    )
    plan = {
        "job": output.parent.name if output.name == "launch" else output.name,
        "authorization": "USER-APPROVED v25-D K-P1",
        "training": False,
        "hard_wall_seconds": 5400,
        "model": model_plan["model"],
        "base_sha256": model_plan["config"]["evaluation_spec"]["base_sha256"],
        "packages": contract["packages"],
        "controller": contract["controller"],
        "tool_cards": {"path": "cards.json", "sha256": cards_sha256},
        "evaluation_manifest_sha256": digest(files["evaluation/manifest.json"]),
        "files": {
            name: base64.b64encode(value).decode() for name, value in files.items()
        },
        "pins": {name: digest(value) for name, value in files.items()},
    }
    report = seal(plan, files["scripts/v25_card_eval.py"], output)
    selected = {row["id"]: row for row in raw}
    (output / "scoring.local.jsonl").write_bytes(
        b"".join(
            encoded(
                {
                    "id": sid,
                    "label": selected[sid]["label"],
                    "history": bool(selected[sid]["history"]),
                }
            )
            for sid in ids
        )
    )
    report.update(
        passed=True,
        samples_per_variant=152,
        variants=["off", "on"],
        evaluation_labels_uploaded=False,
        final_states_uploaded=False,
        score_on="Mac CPU",
        source_contract_commit=contract["commit"],
        inference_delta="tool_cards only; untouched base model for both variants",
        gate={"score_gain_minimum": 3.0, "empty_increase_maximum": 5},
    )
    (output / "cpu-preflight.json").write_bytes(encoded(report))
    return report


def panel(stage, base, output, cards):
    from submission_entrypoint import runtime_config
    from submission_runtime import HardWatchdog, run_guarded_samples
    from v20_g1_evaluate import verify_files
    from v21_offline_guard import install

    from lifemate.run_io import RunStore

    install()
    plan = json.loads((stage / "config.json").read_text())
    manifest = json.loads((stage / "evaluation/manifest.json").read_text())
    verify_files(stage / "evaluation", manifest["files_sha256"])
    rows = [
        json.loads(line)
        for line in (stage / "evaluation/gold.jsonl").read_text().splitlines()
    ]
    validate_visible(rows)
    if [row["id"] for row in rows] != manifest["ids"]:
        raise ValueError("Paired evaluation row order changed")
    config = runtime_config(plan["controller"], measurement_budget=True)
    if cards == "on":
        config["tool_cards"] = {
            **plan["tool_cards"],
            "path": str(stage / plan["tool_cards"]["path"]),
        }
    settings = {
        "root": str(stage / "evaluation/data"),
        "split": "train",
        "model": str(base),
        "config": config,
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "fewshot": None,
        "initial_state_hashes": manifest["initial_state_hashes"],
    }
    from v25_base_sample import BaseGoldSample

    watchdog = HardWatchdog(
        BaseGoldSample, settings, startup=900, seconds=50, measurement_budget=True
    )
    with RunStore(
        output,
        {
            "panel": "A152-gold",
            "cards": cards,
            "status": "running",
            "watchdog_seconds": 50,
            "base_model": True,
        },
        manifest["ids"],
        resume=False,
    ) as store:
        run_guarded_samples(rows, store, watchdog, output.with_suffix(".attempts"))
        store.update_metadata({"status": "complete"})


def run(plan):
    if (
        plan["authorization"] != "USER-APPROVED v25-D K-P1"
        or plan["training"] is not False
    ):
        raise ValueError("Require an authorized K-P1 inference plan")
    if not 0 < plan["hard_wall_seconds"] <= 5400 or any(
        "scoring" in name for name in plan["files"]
    ):
        raise ValueError("K-P1 must be bounded and label-free")
    import hashlib

    stage = Path("/kaggle/temp") / plan["job"]
    output = Path("/kaggle/working")
    deadline = time.monotonic() + plan["hard_wall_seconds"] - 100
    for name, encoded in plan["files"].items():
        path = (stage / name).resolve()
        content = base64.b64decode(encoded, validate=True)
        if (
            not path.is_relative_to(stage)
            or hashlib.sha256(content).hexdigest() != plan["pins"][name]
        ):
            raise ValueError("Sealed K-P1 input changed or escaped its root")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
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
    from v20_g1_evaluate import verify_files
    from v20_model_download import download_model

    from lifemate.run_io import atomic_json

    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 1200, time.monotonic() + 900))
    verify_files(base, plan["base_sha256"])
    atomic_json(
        stage / "config.json",
        {k: v for k, v in plan.items() if k not in {"files", "pins"}},
    )
    atomic_json(
        output / "input-provenance.json",
        {
            "job": plan["job"],
            "file_pins": plan["pins"],
            "base_pins": plan["base_sha256"],
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "training": False,
            "tool_cards": plan["tool_cards"],
            "watchdog_seconds": 50,
        },
    )
    processes, logs = [], []
    try:
        for index, cards in enumerate(("off", "on")):
            log = (output / f"kp1-{cards}.log").open("w")
            logs.append(log)
            processes.append(
                subprocess.Popen(
                    [
                        sys.executable,
                        str(stage / "scripts/v25_card_eval.py"),
                        "panel",
                        "--stage",
                        str(stage),
                        "--base",
                        str(base),
                        "--output",
                        str(output / f"kp1-{cards}.jsonl"),
                        "--cards",
                        cards,
                    ],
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
        if any(p.wait(timeout=max(1, deadline - time.monotonic())) for p in processes):
            raise RuntimeError("Retain partial K-P1 evidence")
    finally:
        for p in processes:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGTERM)
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
        for log in logs:
            log.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path)
    modes = parser.add_subparsers(dest="mode")
    prep = modes.add_parser("prepare")
    for name in ("repo", "root", "output", "cards-path", "cards-sha256"):
        prep.add_argument("--" + name, required=True)
    evaluate = modes.add_parser("panel")
    for name in ("stage", "base", "output"):
        evaluate.add_argument("--" + name, type=Path, required=True)
    evaluate.add_argument("--cards", choices=("on", "off"), required=True)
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
