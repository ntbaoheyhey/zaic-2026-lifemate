"""Evaluate checkpoint queues on the second GPU without blocking training."""

from __future__ import annotations

import argparse
import copy
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from lifemate.run_io import atomic_json


def checkpoint_spec(config, checkpoint):
    from v20_g1_evaluate import sha

    record = json.loads((checkpoint / "training.json").read_text())
    spec = copy.deepcopy(config["evaluation_spec"])
    if any(name.startswith("RATIONALE_") for name in config["arm"]["datasets"]):
        spec["controller"]["rationale"] = True
    spec.update(
        job=config["job"],
        alpha=1.0,
        training_provenance_sha256=sha(checkpoint / "input-provenance.json"),
        checkpoint_record="training.json",
        checkpoint_record_sha256=sha(checkpoint / "training.json"),
        adapter_directory="adapter",
        adapter_sha256=record["adapter_sha256"],
        skipped_steps=record["state"]["skips"],
        inference_transform="untied-merge-cache-i10",
    )
    return spec


def selected_ids(config, panel, manifest):
    ids = config["h20_ids"] if panel == "H20" else manifest["panels"][panel]
    limit = config.get("evaluation_limits", {}).get(panel)
    return ids[:limit] if limit else ids


def evaluate(config, checkpoint, panel, destination):
    from submission_entrypoint import runtime_config
    from submission_runtime import HardWatchdog, run_guarded_samples
    from v20_g1_evaluate import G1GoldSample, evaluation_rows
    from v20_score_g0 import collect_panel, rollout_metric
    from v22_asr_task_eval import PairedASRSample
    from v22_measurement import at_budget

    from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
    from lifemate.run_io import RunStore

    spec = checkpoint_spec(config, checkpoint)
    bundle = Path(config["evaluation_bundle"])
    mode = "audio" if panel == "A152" else "gold"
    scoring_rows = config["scoring_rows"]
    if panel == "SYNTH_HOLD":
        from v23_synth_hold import evaluation_inputs

        bundle, rows, manifest, scoring_rows = evaluation_inputs(config)
        ids = manifest["ids"]
    else:
        rows, manifest = evaluation_rows(bundle, mode, spec)
        ids = selected_ids(config, panel, manifest)
    indexed = {r["id"]: r for r in rows}
    rows = [indexed[sid] for sid in ids]
    seconds = config.get("watchdog_seconds", 50)
    settings = {
        "root": str(bundle / "data"),
        "split": "train",
        "model": config["base"],
        "config": runtime_config(
            {**spec["controller"], "timeout": seconds}, measurement_budget=True
        ),
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "fewshot": None,
        "initial_state_hashes": manifest["initial_state_hashes"],
        "training": str(checkpoint),
        "fit_spec": spec,
    }
    if panel == "A152":
        settings["asr_model"] = config["asr_model"]
        settings["asr_kind"] = config.get("asr_kind", "qwen")
    destination.mkdir(parents=True, exist_ok=True)
    prediction = destination / (panel + ".jsonl")
    watchdog = HardWatchdog(
        PairedASRSample if panel == "A152" else G1GoldSample,
        settings,
        startup=600,
        seconds=seconds,
        measurement_budget=True,
    )
    with RunStore(
        prediction,
        {
            "panel": panel,
            "watchdog_seconds": seconds,
            "status": "running",
            "batch_all_sample_clips": mode == "audio",
            "asr_kind": settings.get("asr_kind"),
        },
        ids,
        resume=False,
    ) as store:
        run_guarded_samples(rows, store, watchdog, destination / "attempts")
        store.update_metadata({"status": "complete"})
    # Labels are in a separate private scoring file. They are never passed to
    # the inference worker or referenced by the trainer's pool configuration.
    raw = {r["id"]: r for r in read_jsonl(scoring_rows)}
    measured = collect_panel([prediction], ids)
    root = bundle / "data"
    score = rollout_metric(
        measured,
        ids,
        root,
        raw,
        tools_from_catalog(root, "train"),
        load_runtime(root, "train"),
    )
    record = json.loads((checkpoint / "training.json").read_text())
    summary = {
        "complete": score["complete"],
        "checkpoint": checkpoint.name,
        "arm": config["arm_name"],
        "sources_seen": record["state"]["sources_seen"],
        "panel": panel,
        "asr": config["asr_name"] if mode == "audio" else "gold",
        "asr_kind": settings.get("asr_kind"),
        "batch_all_sample_clips": mode == "audio",
        "empty": sum(not p["tool_calls"] for p in measured["predictions"].values()),
        **at_budget(score, seconds),
        "at_30": at_budget(score, 30),
        "final_all_data": config["arm"]["final_all_data"],
    }
    atomic_json(destination / "score.json", score)
    atomic_json(destination / "summary.json", summary)
    return summary


def pending_panels(work):
    result = []
    for path in sorted((work / "evaluation-queue").glob("*.json")):
        item = json.loads(path.read_text())
        folder = work / "evaluation" / path.stem
        for panel in item.get("panel_order", ("H20", "SYNTH_HOLD", "A152", "H150")):
            if panel in item["panels"] and not any(
                (folder / (panel + suffix)).exists()
                for suffix in (".summary.json", ".failed.json")
            ):
                result.append((path.stem, panel))
    return result


def retained_checkpoints(work):
    latest = json.loads((work / "latest.json").read_text())["checkpoint"]
    keep, ranked = {latest}, []
    for path in (work / "evaluation-queue").glob("*.json"):
        if json.loads(path.read_text()).get("public_requested"):
            keep.add(path.stem)
    for folder in (work / "checkpoints").iterdir():
        if folder.name.startswith("."):
            continue
        record = json.loads((folder / "training.json").read_text())
        if record["epoch_end"]:
            keep.add(folder.name)
        summary = work / "evaluation" / folder.name / "H20.summary.json"
        if summary.exists():
            measured = json.loads(summary.read_text())
            ranked.append((measured["value"], measured["sources_seen"], folder.name))
        else:
            keep.add(folder.name)
    if ranked:
        keep.add(max(ranked)[2])
    keep.update(name for name, _ in pending_panels(work))
    return keep


def monitor(config_path, work, deadline):
    """Retry an infrastructure failure up to three times, preserving each log."""

    def terminate(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, terminate)
    while time.monotonic() < deadline:
        pending = pending_panels(work)
        if not pending:
            if (work / "training-finished.json").exists():
                break
            time.sleep(2)
            continue
        name, panel = pending[0]
        folder = work / "evaluation" / name
        folder.mkdir(parents=True, exist_ok=True)
        attempts = sorted(folder.glob(panel + "-attempt-*"))
        if len(attempts) >= 3:
            atomic_json(
                folder / (panel + ".failed.json"),
                {"attempts": 3, "infrastructure_error": True},
            )
            continue
        attempt = folder / f"{panel}-attempt-{len(attempts) + 1}"
        attempt.mkdir()
        command = [
            sys.executable,
            str(Path(__file__)),
            "panel",
            "--config",
            str(config_path),
            "--checkpoint",
            str(work / "checkpoints" / name),
            "--panel",
            panel,
            "--output",
            str(attempt),
        ]
        with (attempt / "process.log").open("w") as log:
            process = subprocess.Popen(
                command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
            )
            try:
                code = process.wait(timeout=max(1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                break
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait()
        if code == 0 and (attempt / "summary.json").exists():
            atomic_json(
                folder / (panel + ".summary.json"),
                json.loads((attempt / "summary.json").read_text()),
            )
        else:
            atomic_json(
                attempt / "infrastructure-error.json",
                {"exit_code": code, "attempt": len(attempts) + 1},
            )
            continue
        for checkpoint in (work / "checkpoints").iterdir():
            if not checkpoint.name.startswith(
                "."
            ) and checkpoint.name not in retained_checkpoints(work):
                # Preserve the identity receipts and small measurements.
                shutil.rmtree(checkpoint / "adapter", ignore_errors=True)
    atomic_json(work / "evaluation-monitor.json", {"pending": pending_panels(work)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    panel = sub.add_parser("panel")
    panel.add_argument("--checkpoint", type=Path, required=True)
    panel.add_argument(
        "--panel", choices=("H20", "A152", "H150", "SYNTH_HOLD"), required=True
    )
    panel.add_argument("--output", type=Path, required=True)
    panel.add_argument("--config", type=Path, required=True)
    monitor_parser = sub.add_parser("monitor")
    monitor_parser.add_argument("--config", type=Path, required=True)
    monitor_parser.add_argument("--work", type=Path, required=True)
    monitor_parser.add_argument("--seconds", type=float, required=True)
    args = parser.parse_args()
    if args.mode == "panel":
        print(
            json.dumps(
                evaluate(
                    json.loads(args.config.read_text()),
                    args.checkpoint,
                    args.panel,
                    args.output,
                )
            ),
            flush=True,
        )
    else:
        monitor(args.config, args.work, time.monotonic() + args.seconds)


if __name__ == "__main__":
    main()
