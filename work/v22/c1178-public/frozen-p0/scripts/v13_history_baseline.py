"""T032 single-antecedent diagnostic; reuse unchanged T026 runtime and scorer."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import shutil
from pathlib import Path
from unittest.mock import patch

import v13_task_baseline as baseline
from submission_runtime import HardWatchdog, run_guarded_samples

from lifemate.data import make_input
from lifemate.native_agent import build_messages
from lifemate.run_io import RunStore, atomic_json, timestamp

TICKET = "T-032"
ORIGINAL = Path("outputs/v13-eng/t026-baseline-01/prepared")


def row_sha(row):
    return hashlib.sha256(baseline.canonical(row).encode()).hexdigest()


def validate_input(row, pins):
    if set(row) != baseline.INPUT_KEYS or not isinstance(row["id"], str):
        raise ValueError("Only sealed user input fields permitted")
    history = row["history"]
    if (
        not isinstance(row["audio_text"], str)
        or not isinstance(row["context"], dict)
        or not isinstance(history, list)
        or len(history) != 1
        or not isinstance(history[0], dict)
        or set(history[0]) != {"role", "text"}
        or history[0]["role"] != "user"
        or not isinstance(history[0]["text"], str)
        or not history[0]["text"]
    ):
        raise ValueError("Exactly one frozen user/text antecedent required")
    if pins.get(row["id"]) != row_sha(row):
        raise ValueError("Frozen request/history/context changed")


def pipeline_row(row):
    """Translate a sealed transcript to the raw dataset key expected by make_input."""
    value = copy.deepcopy(row)
    value["history"] = [{"role": "user", "audio_text": row["history"][0]["text"]}]
    return value


def history_evidence(messages, row):
    history = {"role": "user", "content": row["history"][0]["text"]}
    request = {
        "role": "user",
        "content": "YÊU CẦU CUỐI CẦN THỰC HIỆN:\n" + row["audio_text"],
    }
    if messages.count(history) != 1 or messages.count(request) != 1:
        raise ValueError("Frozen antecedent/request missing or duplicated in render")
    h, r = messages.index(history), messages.index(request)
    if h >= r:
        raise ValueError("Antecedent must precede current request")
    return {
        "history_index": h,
        "request_index": r,
        "history_sha256": row_sha(history),
        "messages_sha256": row_sha(messages),
    }


class HistoryTaskSample(baseline.TaskSample):
    def __init__(self, settings):
        settings = dict(settings)
        self.input_pins = settings.pop("input_sha256_by_id", None)
        if not isinstance(self.input_pins, dict) or not self.input_pins:
            raise ValueError("Frozen user-input hashes required; no references")
        super().__init__(settings)

    def __call__(self, row, publish):
        from lifemate import backends

        validate_input(row, self.input_pins)
        runtime_row = pipeline_row(row)

        def validate_runtime(value):
            if baseline.canonical(value) != baseline.canonical(runtime_row):
                raise ValueError(
                    "Raw pipeline input differs from frozen text projection"
                )

        audits = []
        original_render = backends.render_chat

        def render(tokenizer, messages, **kwargs):
            if kwargs.get("tokenize") and kwargs.get("add_generation_prompt"):
                audits.append(history_evidence(messages, row))
            return original_render(tokenizer, messages, **kwargs)

        def progress(value):
            publish({**value, "history_audit": copy.deepcopy(audits)})

        with (
            patch.object(
                baseline,
                "validate_input",
                validate_runtime,
            ),
            patch.object(backends, "render_chat", render),
        ):
            result = super().__call__(runtime_row, progress)
        if len(audits) != len(result["trace"]["prompt_audit"]):
            raise ValueError("History/render audit count differs")
        result["trace"]["history_audit"] = audits
        return result


def prepare(root, output):
    if output.exists() or output.is_absolute():
        raise ValueError("Fresh relative preparation directory required")
    ticket_path = Path("outputs/handoff/v13/tickets") / (TICKET + ".json")
    ticket = json.loads(ticket_path.read_text())
    if ticket["stage"] not in {"approved", "running"} or ticket["decided_by"] != "ARCH":
        raise ValueError("ARCH CPU preparation approval required")
    spec = ticket["design"]["dataset"]
    for name in ("source", "manifest", "references", "arch_review"):
        if baseline.digest(spec[name]) != spec[name + "_sha256"]:
            raise ValueError("Reviewed history dataset changed: " + name)
    original = json.loads((ORIGINAL / "plan.json").read_text())
    rows = baseline.read_jsonl(spec["source"])
    if len(rows) != 50 or [r["id"] for r in rows] != original["ids"]:
        raise ValueError("Exact fixed50 original order required")
    pins = {r["id"]: row_sha(r) for r in rows}
    render_audit = []
    for row in rows:
        validate_input(row, pins)
        item = make_input(pipeline_row(row), "train")
        if item["history"] != row["history"] or item["request"] != row["audio_text"]:
            raise ValueError("Raw dataset boundary changed history or request")
        render_audit.append(
            {"id": row["id"], **history_evidence(build_messages(item), row)}
        )
    if baseline.digest(spec["references"]) != original["references_sha256"]:
        raise ValueError("Original references changed")
    if baseline.verify_model(baseline.MODEL) != original["model_identity"]:
        raise ValueError("Retained model changed")
    if baseline.runtime_identity() != original["runtime_identity"]:
        raise ValueError("Retained runtime changed")
    bank = baseline.MMRQuotaBank(baseline.BANK)
    if bank.pin != original["bank_pin"] or baseline.CONFIG != original["config"]:
        raise ValueError("Retained inference policy changed")
    for name, expected in original["runtime_sha256"].items():
        if baseline.digest(root / name) != expected:
            raise ValueError("Original runtime/environment changed")
    conversion = json.loads((baseline.MODEL / "run.json").read_text())
    best = json.loads(Path("research/lifemate/BEST.json").read_text())
    if (
        conversion["source_run_sha256"] != best["llm"]["export_run_sha256"]
        or conversion["conservative_llm"] >= 5_000_000_000
        or conversion["conservative_total"] >= 6_000_000_000
    ):
        raise ValueError("Retained BEST/parameter audit changed")
    # Every inference/scorer dependency below must remain byte-identical to T026.
    for name in (
        "scripts/v13_task_baseline.py",
        "scripts/submission_runtime.py",
        "scripts/p11_mmr_quota.py",
        "scripts/l10_dynamic_fewshot.py",
        "scripts/v13_dfit.py",
        "scripts/diagnose_runs.py",
        "scripts/diagnose_v10.py",
        "scripts/r11_rationalize.py",
    ):
        if baseline.digest(name) != original["source_sha256"][name]:
            raise ValueError("Historical inference dependency changed: " + name)
    for name, expected in original["source_sha256"].items():
        if name.startswith("src/lifemate/") and baseline.digest(name) != expected:
            raise ValueError("Retained runtime source changed: " + name)
    output.mkdir(parents=True)
    shutil.copyfile(spec["source"], output / "inputs.jsonl")
    shutil.copyfile(spec["references"], output / "references.jsonl")
    sources = sorted(Path("src/lifemate").glob("*.py")) + sorted(
        Path("scripts").glob("*.py")
    )
    for path in sources:
        target = output / "code" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    atomic_json(output / "history-render.json", render_audit)
    plan = {
        k: original[k]
        for k in (
            "ids",
            "model",
            "model_identity",
            "bank",
            "bank_pin",
            "parameter_audit",
            "config",
            "runtime_identity",
            "runtime_sha256",
        )
    }
    plan.update(
        ticket=TICKET,
        created_at=timestamp(),
        inputs=str(output / "inputs.jsonl"),
        inputs_sha256=baseline.digest(output / "inputs.jsonl"),
        references_sha256=baseline.digest(output / "references.jsonl"),
        input_sha256_by_id=pins,
        source_sha256={str(p): baseline.digest(p) for p in sources},
        input_sha256={
            str(p): baseline.digest(p)
            for p in [
                ticket_path,
                ORIGINAL / "plan.json",
                Path(spec["source"]),
                Path(spec["manifest"]),
                Path(spec["arch_review"]),
                baseline.MODEL / "run.json",
            ]
        },
        history_render_sha256=baseline.digest(output / "history-render.json"),
        limitation="All original histories empty; single immediate antecedent only; T026 historical anchor, no causal gain",
    )
    atomic_json(output / "plan.json", plan)
    return plan


def infer(root, plan_path):
    plan = json.loads(plan_path.read_text())
    ticket = json.loads(
        (Path("outputs/handoff/v13/tickets") / (TICKET + ".json")).read_text()
    )
    if (
        ticket["stage"] not in {"approved", "running"}
        or ticket.get("launch_approved") is not True
        or ticket["decided_by"] != "ARCH"
        or ticket.get("approved_plan_sha256") != baseline.digest(plan_path)
    ):
        raise ValueError("Separate exact ARCH model launch approval required")
    if baseline.runtime_identity() != plan["runtime_identity"]:
        raise ValueError("Execution runtime changed")
    for name, expected in plan["source_sha256"].items():
        if baseline.digest(name) != expected:
            raise ValueError("Execution source changed")
    for name, expected in plan["runtime_sha256"].items():
        if baseline.digest(root / name) != expected:
            raise ValueError("Runtime/environment changed")
    if (
        baseline.verify_model(Path(plan["model"])) != plan["model_identity"]
        or baseline.digest(plan["inputs"]) != plan["inputs_sha256"]
        or plan["config"] != baseline.CONFIG
    ):
        raise ValueError("Model/input/policy changed")
    rows = baseline.read_jsonl(plan["inputs"])
    if len(rows) != 50 or [r["id"] for r in rows] != plan["ids"]:
        raise ValueError("Frozen fixed50 membership changed")
    for row in rows:
        validate_input(row, plan["input_sha256_by_id"])
    if shutil.disk_usage(".").free < 60 * 2**30:
        raise RuntimeError("Disk floor")
    lock = Path("outputs/handoff/mac-model.lockdir")
    lock.mkdir()
    owner = {
        "session": "ENG",
        "job": TICKET,
        "pid": os.getpid(),
        "started_at": timestamp(),
    }
    atomic_json(lock / "owner.json", owner)
    try:
        settings = {
            "root": str(root),
            **{
                k: plan[k]
                for k in ("model", "bank", "bank_pin", "config", "input_sha256_by_id")
            },
        }
        output = plan_path.parent / "predictions.jsonl"
        metadata = {
            "ticket": TICKET,
            "status": "starting",
            "samples": 50,
            "plan_sha256": baseline.digest(plan_path),
            "config": baseline.CONFIG,
        }
        watchdog = HardWatchdog(HistoryTaskSample, settings)
        with RunStore(output, metadata, plan["ids"]) as store:
            run_guarded_samples(rows, store, watchdog, output.with_suffix(".watchdog"))
            store.update_metadata(
                {"status": "complete", "model_load_seconds": watchdog.load_seconds}
            )
    finally:
        if json.loads((lock / "owner.json").read_text()) != owner:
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
        plan = prepare(args.root, args.output)
        print(
            json.dumps(
                {
                    "plan": str(args.output / "plan.json"),
                    "sources": len(plan["source_sha256"]),
                    "samples": len(plan["ids"]),
                }
            )
        )
    elif args.mode == "infer":
        infer(args.root, args.output / "plan.json")
    else:
        plan = json.loads((args.output / "plan.json").read_text())
        if (
            baseline.digest(args.output / "references.jsonl")
            != plan["references_sha256"]
        ):
            raise ValueError("Frozen task references changed")
        run = json.loads((args.output / "predictions.run.json").read_text())
        if run["status"] != "complete" or run["samples"] != 50:
            raise ValueError("Only score terminal full50 diagnostic")
        report = baseline.score_rows(
            baseline.read_jsonl(args.output / "references.jsonl"),
            baseline.read_jsonl(args.output / "predictions.jsonl"),
            baseline.read_jsonl(args.output / "predictions.traces.jsonl"),
            baseline.tools_from_catalog(args.root, "train"),
        )
        with (args.output / "report.json").open("x") as stream:
            stream.write(baseline.canonical(report) + "\n")


if __name__ == "__main__":
    main()
