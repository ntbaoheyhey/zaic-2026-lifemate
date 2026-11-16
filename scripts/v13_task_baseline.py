"""T026 fixed synthetic-task diagnostic, with isolated inputs and no replay scorer."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import random
import shutil
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from diagnose_runs import percentile
from diagnose_v10 import classify
from p11_mmr_quota import MMRQuotaBank
from r11_rationalize import digest, verify_model
from submission_runtime import HardWatchdog, RecordedEnvironment, run_guarded_samples
from v13_dfit import BANK, CONFIG, MODEL

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.evaluate import score_calls
from lifemate.pipeline import run_sample
from lifemate.run_io import RunStore, atomic_json, timestamp

INPUT_KEYS = {"id", "audio_text", "context", "history"}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def validate_input(row):
    if set(row) != INPUT_KEYS or not isinstance(row["id"], str) or row["history"] != []:
        raise ValueError(
            "Only original ID, sealed request/context and empty history permitted"
        )
    if not isinstance(row["audio_text"], str) or not isinstance(row["context"], dict):
        raise TypeError("Invalid task input")


def runtime_identity():
    return {
        "python": platform.python_version(),
        "packages": {
            name: importlib.metadata.version(name)
            for name in (
                "mlx",
                "mlx-lm",
                "transformers",
                "tokenizers",
                "numpy",
                "scipy",
                "safetensors",
            )
        },
    }


def project_tasks(journal):
    inputs, references = [], []
    for entry in journal:
        if entry["ok"] is not True:
            raise ValueError("Unverified task reference")
        task = entry["sealed"]["task"]
        row = {
            "id": entry["source_id"],
            "audio_text": task["request"],
            "context": copy.deepcopy(task["context"]),
            "history": copy.deepcopy(task["history"]),
        }
        validate_input(row)
        inputs.append(row)
        references.append(
            {
                "id": row["id"],
                "slot_id": entry["slot_id"],
                "tool_calls": copy.deepcopy(entry["actual_calls"]),
                "state_hash": entry["final_hash"],
                "app": entry["sealed"]["spec"]["write"]["name"].split(".")[0],
            }
        )
    if not inputs or len({r["id"] for r in inputs}) != len(inputs):
        raise ValueError("Distinct original sources required")
    return inputs, references


def score_rows(references, predictions, traces, catalog):
    """Use sealed effects and actual-call evidence; never construct a ToolEnv."""
    expected = {r["id"]: r for r in references}
    if len(expected) != len(references) or not expected:
        raise ValueError("Invalid references")
    indexes = []
    for rows in (predictions, traces):
        by_id = {r["id"]: r for r in rows}
        if len(by_id) != len(rows) or set(by_id) - set(expected):
            raise ValueError("Duplicate or unexpected output source")
        indexes.append(by_id)
    pred_by_id, trace_by_id = indexes
    details = []
    for ident, reference in expected.items():
        pred, trace = pred_by_id.get(ident), trace_by_id.get(ident)
        missing = pred is None or trace is None
        trace = trace or {}
        calls = pred["tool_calls"] if pred else []
        gold = reference["tool_calls"]
        state_match = bool(pred and pred["state_hash"] == reference["state_hash"])
        failure = missing or bool(
            trace.get("timed_out") or trace.get("execution_error")
        )
        if not missing and not failure:
            actual = [
                event["executed"]
                for event in trace.get("trace", [])
                if "executed" in event
            ]
            if (
                actual != calls
                or trace.get("pending_tool_call") is not None
                or trace.get("actual_calls_complete") is False
            ):
                raise ValueError("Actual-call evidence mismatch")
        value = 0.0 if failure else score_calls(calls, gold, catalog, state_match)
        detail = {
            "id": ident,
            "app": reference["app"],
            "score": value,
            "score_with_recorded_timeouts": value,
            "state_match": state_match,
            "timed_out": bool(trace.get("timed_out")),
            "execution_error": bool(trace.get("execution_error")),
            "missing": missing,
            "elapsed_seconds": trace.get("elapsed_seconds"),
            "exact_calls": calls == gold,
            "predicted_calls": len(calls),
        }
        detail["error_group"], detail["argument_subtype"] = classify(
            calls, gold, detail, catalog
        )
        details.append(detail)
    scores = [100 * row["score"] for row in sorted(details, key=lambda r: r["id"])]
    rng = random.Random(13001)
    means = [
        sum(rng.choice(scores) for _ in scores) / len(scores) for _ in range(10000)
    ]
    times = [r["elapsed_seconds"] for r in details if r["elapsed_seconds"] is not None]
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in times):
        raise ValueError("Invalid timing")
    return {
        "kind": "Synthetic diagnostic proxy; not official benchmark or gain evidence",
        "samples": len(details),
        "score": sum(scores) / len(scores),
        "diagnostic_ci95": [percentile(means, 0.025), percentile(means, 0.975)],
        "bootstrap_seed": 13001,
        "bootstrap_repeats": 10000,
        "full_success": sum(r["score"] == 1 for r in details),
        "exact_read_write_success": sum(
            r["score"] == 1 and r["exact_calls"] for r in details
        ),
        "error_groups": dict(Counter(r["error_group"] for r in details)),
        "timeouts": sum(r["timed_out"] for r in details),
        "execution_errors": sum(r["execution_error"] for r in details),
        "p95_seconds": percentile(times, 0.95),
        "by_app": {
            app: {
                "samples": len(rows),
                "score": 100 * sum(r["score"] for r in rows) / len(rows),
                "full_success": sum(r["score"] == 1 for r in rows),
                "timeouts": sum(r["timed_out"] for r in rows),
                "error_groups": dict(Counter(r["error_group"] for r in rows)),
                "p95_seconds": percentile(
                    [
                        r["elapsed_seconds"]
                        for r in rows
                        if r["elapsed_seconds"] is not None
                    ],
                    0.95,
                ),
            }
            for app in sorted({r["app"] for r in details})
            for rows in [[r for r in details if r["app"] == app]]
        },
        "details": details,
    }


class TaskSample:
    def __init__(self, settings):
        if (
            set(settings) != {"root", "model", "bank", "bank_pin", "config"}
            or settings["config"] != CONFIG
        ):
            raise ValueError("Unexpected worker input or changed retained policy")
        from lifemate.backends import MLXBackend

        self.root = Path(settings["root"])
        self.runtime = load_runtime(self.root, "train")
        self.catalog = tools_from_catalog(self.root, "train")
        self.bank = MMRQuotaBank(settings["bank"])
        if self.bank.pin != settings["bank_pin"]:
            raise ValueError("MMR bank changed")
        self.backend = MLXBackend(settings["model"], context_limit=16384)

    def __call__(self, row, publish):
        from lifemate import backends, fewshot

        validate_input(row)
        audits, latest_demo_ids, progress = [], [], {}

        def publish_progress(value):
            progress.clear()
            progress.update(value)
            publish({**value, "prompt_audit": copy.deepcopy(audits)})

        env = RecordedEnvironment(
            self.runtime.ToolEnv("train", row["id"], root=self.root), publish_progress
        )
        original_inject, original_render = fewshot.inject, backends.render_chat

        def inject(messages, selected):
            latest_demo_ids[:] = [r["id"] for r in selected]
            if row["id"] in latest_demo_ids:
                raise ValueError("Original-source demonstration leakage")
            return original_inject(messages, selected)

        def render(*args, **kwargs):
            value = original_render(*args, **kwargs)
            if kwargs.get("tokenize") and kwargs.get("add_generation_prompt"):
                audits.append(
                    {
                        "source_ids": list(latest_demo_ids),
                        "prompt_tokens": len(value),
                        "prompt_token_sha256": hashlib.sha256(
                            canonical(value).encode()
                        ).hexdigest(),
                    }
                )
                publish({**progress, "prompt_audit": copy.deepcopy(audits)})
            return value

        self.backend.start_sample()
        with (
            patch.object(fewshot, "inject", inject),
            patch.object(backends, "render_chat", render),
        ):
            prediction, trace, _ = run_sample(
                row,
                "train",
                self.root,
                self.catalog,
                env,
                self.backend,
                fewshot_bank=self.bank,
                **CONFIG,
            )
        turns = trace.get("fewshot", {}).get("turns", [])
        if any(row["id"] in turn["source_ids"] for turn in turns):
            raise ValueError("Original-source demonstration leakage")
        # A context or time failure may stop between selecting demos and model render.
        if len(audits) > len(turns) or any(
            a["source_ids"] != b["source_ids"] for a, b in zip(audits, turns)
        ):
            raise ValueError("Prompt/demo audit mismatch")
        trace["prompt_audit"] = audits
        env.snapshot()
        return {"prediction": prediction, "trace": trace}


def prepare(root, output):
    if output.exists() or output.is_absolute():
        raise ValueError("Fresh relative preparation directory required")
    ticket_path = Path("outputs/handoff/v13/tickets/T-026.json")
    ticket = json.loads(ticket_path.read_text())
    if ticket["stage"] != "approved" or ticket["decided_by"] != "ARCH":
        raise ValueError("ARCH preparation approval required")
    specification = ticket["design"]["dataset"]
    source = Path(specification["source"])
    if (
        digest(source) != specification["source_sha256"]
        or digest(specification["review"]) != specification["review_sha256"]
    ):
        raise ValueError("T024 reviewed source changed")
    entries = [json.loads(line) for line in source.read_text().splitlines()]
    inputs, references = project_tasks(entries)
    if len(inputs) != 50:
        raise ValueError("All50 fixed slots required")
    model_identity = verify_model(MODEL)
    bank = MMRQuotaBank(BANK)
    conversion = json.loads((MODEL / "run.json").read_text())
    best = json.loads(Path("research/lifemate/BEST.json").read_text())
    if (
        conversion["source_run_sha256"] != best["llm"]["export_run_sha256"]
        or conversion["conservative_llm"] >= 5_000_000_000
        or conversion["conservative_total"] >= 6_000_000_000
    ):
        raise ValueError("Retained model/parameter audit changed")
    output.mkdir(parents=True)
    for name, rows in (("inputs.jsonl", inputs), ("references.jsonl", references)):
        (output / name).write_text("".join(canonical(row) + "\n" for row in rows))
    source_paths = sorted(Path("src/lifemate").glob("*.py")) + sorted(
        Path("scripts").glob("*.py")
    )
    for path in source_paths:
        target = output / "code" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    runtime = [
        root / "train/train_tools_catalog.json",
        *sorted((root / "train/zaic_tools").rglob("*.py")),
    ]
    runtime.extend(
        root / "train/train_environment" / row["id"] / "state.json" for row in inputs
    )
    plan = {
        "ticket": "T-026",
        "created_at": timestamp(),
        "ids": [r["id"] for r in inputs],
        "inputs": str(output / "inputs.jsonl"),
        "inputs_sha256": digest(output / "inputs.jsonl"),
        "references_sha256": digest(output / "references.jsonl"),
        "source_sha256": {str(p): digest(p) for p in source_paths},
        "runtime_sha256": {str(p.relative_to(root)): digest(p) for p in runtime},
        "input_sha256": {
            str(p): digest(p)
            for p in [
                source,
                ticket_path,
                Path(specification["review"]),
                MODEL / "run.json",
            ]
        },
        "model": str(MODEL),
        "model_identity": model_identity,
        "bank": str(BANK),
        "bank_pin": bank.pin,
        "parameter_audit": {
            k: conversion[k] for k in ("conservative_llm", "conservative_total")
        },
        "config": CONFIG,
        "runtime_identity": runtime_identity(),
    }
    atomic_json(output / "plan.json", plan)
    return plan


def infer(root, plan_path):
    plan = json.loads(plan_path.read_text())
    ticket = json.loads(Path("outputs/handoff/v13/tickets/T-026.json").read_text())
    if (
        ticket["stage"] not in {"approved", "running"}
        or ticket.get("launch_approved") is not True
        or ticket["decided_by"] != "ARCH"
    ):
        raise ValueError("Separate ARCH model launch approval required")
    if ticket.get("approved_plan_sha256") != digest(plan_path):
        raise ValueError("Exact execution plan not approved")
    if runtime_identity() != plan["runtime_identity"]:
        raise ValueError("Execution runtime changed")
    for path, expected in plan["source_sha256"].items():
        if digest(path) != expected:
            raise ValueError("Execution source changed")
    for path, expected in plan["runtime_sha256"].items():
        if digest(root / path) != expected:
            raise ValueError("Runtime changed")
    if (
        verify_model(Path(plan["model"])) != plan["model_identity"]
        or digest(plan["inputs"]) != plan["inputs_sha256"]
        or plan["config"] != CONFIG
    ):
        raise ValueError("Model/input/policy changed")
    rows = read_jsonl(plan["inputs"])
    if [r["id"] for r in rows] != plan["ids"]:
        raise ValueError("Frozen task membership differs")
    for row in rows:
        validate_input(row)
    if shutil.disk_usage(".").free < 60 * 2**30:
        raise RuntimeError("Disk floor")
    lock = Path("outputs/handoff/mac-model.lockdir")
    lock.mkdir()
    owner = {
        "session": "ENG",
        "job": "T-026",
        "pid": os.getpid(),
        "started_at": timestamp(),
    }
    atomic_json(lock / "owner.json", owner)
    try:
        # No plan or reference path is passed to the model worker.
        settings = {
            "root": str(root),
            **{k: plan[k] for k in ("model", "bank", "bank_pin", "config")},
        }
        output = plan_path.parent / "predictions.jsonl"
        metadata = {
            "ticket": "T-026",
            "status": "starting",
            "samples": 50,
            "plan_sha256": digest(plan_path),
            "config": CONFIG,
        }
        watchdog = HardWatchdog(TaskSample, settings)
        with RunStore(output, metadata, plan["ids"]) as store:
            run_guarded_samples(rows, store, watchdog, output.with_suffix(".watchdog"))
            store.update_metadata(
                {"status": "complete", "model_load_seconds": watchdog.load_seconds}
            )
    finally:
        actual = json.loads((lock / "owner.json").read_text())
        if actual != owner:
            raise RuntimeError("Mac lock ownership changed")
        atomic_json(
            Path("outputs/handoff/mac-model.json"),
            {**owner, "status": "released", "finished_at": timestamp()},
        )
        (lock / "owner.json").unlink()
        lock.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["prepare", "infer", "score"])
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    if args.mode == "prepare":
        prepare(args.root, args.output)
    elif args.mode == "infer":
        infer(args.root, args.output / "plan.json")
    else:
        plan = json.loads((args.output / "plan.json").read_text())
        if digest(args.output / "references.jsonl") != plan["references_sha256"]:
            raise ValueError("Frozen task references changed")
        run = json.loads((args.output / "predictions.run.json").read_text())
        if run["status"] != "complete" or run["samples"] != 50:
            raise ValueError("Only score the terminal full50 diagnostic")
        report = score_rows(
            read_jsonl(args.output / "references.jsonl"),
            read_jsonl(args.output / "predictions.jsonl"),
            read_jsonl(args.output / "predictions.traces.jsonl"),
            tools_from_catalog(args.root, "train"),
        )
        with (args.output / "report.json").open("x") as stream:
            stream.write(canonical(report) + "\n")


if __name__ == "__main__":
    main()
