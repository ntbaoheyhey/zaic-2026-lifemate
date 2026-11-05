"""T-001: frozen train-fit diagnostic; no training and no BEST mutation."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path

from r11_rationalize import digest, verify_model
from submission_runtime import HardWatchdog, RecordedEnvironment, run_guarded_samples

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate.pipeline import run_sample
from lifemate.run_io import RunStore, atomic_json, timestamp

MODEL = Path("models/v10-d-main-4bit")
BANK = Path("outputs/e5-fewshot-bank-v4-02")
TRAINING = Path("outputs/kaggle/v6-ft-main-epoch-01/dataset/train.jsonl")
TRAIN_RUN = Path("outputs/kaggle/v6-ft-main-epoch-01/results/lora-epoch/run.json")
HELDOUT = Path("outputs/v8-r-agent-heldout-150-01/manifest.json")
CONFIG = {
    "controller": "native",
    "timeout": 30,
    "max_steps": 10,
    "max_tokens": 256,
    "fewshot_token_budget": 2048,
    "block_repeated_calls": True,
    "min_generation_seconds": 3,
}


def select_ids(training, original, heldout):
    sources = sorted({r["source_id"] for r in training})
    allowed = set(original["partitions"]["train"])
    forbidden = set(heldout)
    for key, ids in original["partitions"].items():
        if key != "train":
            forbidden.update(ids)
    if len(sources) != 803 or not set(sources) <= allowed or set(sources) & forbidden:
        raise ValueError("Expected 803 actual training sources isolated from heldout")
    return sorted(
        sources, key=lambda s: hashlib.sha256(("v13-dfit-01:" + s).encode()).digest()
    )[:100]


def prepare(root, output):
    if output.exists() or output.is_absolute():
        raise ValueError("Use a fresh relative plan directory")
    original_path = Path("outputs/splits.json")
    original = json.loads(original_path.read_text())
    if digest(root / "train/train.jsonl") != original["dataset_sha256"]:
        raise ValueError("Original dataset hash mismatch")
    training_run = json.loads(TRAIN_RUN.read_text())
    if (
        digest(TRAINING)
        != training_run["provenance"]["bundle"]["files_sha256"]["train.jsonl"]
    ):
        raise ValueError("Actual training data hash mismatch")
    bank = FewShotBank(BANK)
    if bank.pin != training_run["provenance"]["config"]["training_renderer"]["bank"]:
        raise ValueError("Historical E5 training bank differs")
    ids = select_ids(
        read_jsonl(TRAINING), original, json.loads(HELDOUT.read_text())["ids"]
    )
    model = verify_model(MODEL)
    conversion = json.loads((MODEL / "run.json").read_text())
    best = json.loads(Path("research/lifemate/BEST.json").read_text())
    if conversion["source_run_sha256"] != best["llm"]["export_run_sha256"]:
        raise ValueError("Main export provenance differs")
    if (
        conversion["conservative_llm"] >= 5_000_000_000
        or conversion["conservative_total"] >= 6_000_000_000
    ):
        raise ValueError("Parameter budget exceeded")
    by_id = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    rows = [
        {
            k: v
            for k, v in by_id[i].items()
            if k in {"id", "audio", "audio_text", "context", "history"}
        }
        for i in ids
    ]
    output.mkdir(parents=True)
    inputs = output / "inputs.jsonl"
    inputs.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    source_paths = sorted(Path("src/lifemate").glob("*.py")) + sorted(
        Path("scripts").glob("*.py")
    )
    for path in source_paths:
        target = output / "code" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    paths = [
        original_path,
        TRAINING,
        TRAIN_RUN,
        HELDOUT,
        BANK / "manifest.json",
        BANK / "examples.jsonl",
        MODEL / "run.json",
        Path("outputs/handoff/v13/tickets/T-001.json"),
    ]
    plan = {
        "ticket": "T-001",
        "created_at": timestamp(),
        "ids": ids,
        "samples": 100,
        "input_sha256": {str(p): digest(p) for p in paths},
        "source_sha256": {str(output / "code" / p): digest(p) for p in source_paths},
        "dataset_sha256": original["dataset_sha256"],
        "inputs": str(inputs),
        "inputs_sha256": digest(inputs),
        "model": str(MODEL),
        "model_identity": model,
        "bank": str(BANK),
        "bank_pin": bank.pin,
        "config": CONFIG,
        "context_limit": 16384,
        "parameter_audit": {
            k: conversion[k]
            for k in (
                "conservative_llm",
                "conservative_total",
                "source_tensor_elements",
            )
        },
        "selection": "SHA256(v13-dfit-01: + source_id), first100 of803 actual SFT sources",
    }
    atomic_json(output / "plan.json", plan)
    return plan


class EmptyBackend:
    """CPU contract substitute; never presented as model inference."""

    context_limit = 16384

    def __init__(self, model):
        from transformers import AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True)

    def complete(self, messages, **kwargs):
        return ""

    def start_sample(self):
        pass


class DFitSample:
    def __init__(self, settings):
        self.root = Path(settings["root"])
        self.runtime = load_runtime(self.root, "train")
        self.catalog = tools_from_catalog(self.root, "train")
        self.plan = settings["plan"]
        if settings.get("cpu2"):
            self.backend = EmptyBackend(self.plan["model"])
        else:
            from lifemate.backends import MLXBackend

            self.backend = MLXBackend(self.plan["model"], context_limit=16384)
        self.bank = FewShotBank(self.plan["bank"])

    def __call__(self, row, publish):
        if set(row) - {"id", "audio", "audio_text", "context", "history"}:
            raise ValueError("Supervision reached the inference worker")
        env = RecordedEnvironment(
            self.runtime.ToolEnv("train", row["id"], root=self.root), publish
        )
        self.backend.start_sample()
        pred, trace, _ = run_sample(
            row,
            "train",
            self.root,
            self.catalog,
            env,
            self.backend,
            fewshot_bank=self.bank,
            **self.plan["config"],
        )
        if any(
            row["id"] in turn["source_ids"]
            for turn in trace.get("fewshot", {}).get("turns", [])
        ):
            raise ValueError("Self demonstration leakage")
        env.snapshot()
        return {"prediction": pred, "trace": trace}


def infer(root, plan_path, *, cpu2=False):
    plan = json.loads(plan_path.read_text())
    ticket = json.loads(Path("outputs/handoff/v13/tickets/T-001.json").read_text())
    if ticket["stage"] not in {"approved", "running"} or ticket["decided_by"] != "ARCH":
        raise ValueError("ARCH approval required")
    for path, expected in {**plan["source_sha256"], **plan["input_sha256"]}.items():
        if path.endswith("tickets/T-001.json"):
            continue  # Lifecycle changes; the approved snapshot is pinned in plan.
        if digest(path) != expected:
            raise ValueError("Frozen provenance changed: " + path)
    if (
        verify_model(Path(plan["model"])) != plan["model_identity"]
        or digest(root / "train/train.jsonl") != plan["dataset_sha256"]
    ):
        raise ValueError("Frozen model or dataset changed")
    if digest(plan["inputs"]) != plan["inputs_sha256"] or plan["config"] != CONFIG:
        raise ValueError("Frozen inputs or runtime changed")
    rows = read_jsonl(plan["inputs"])
    if [r["id"] for r in rows] != plan["ids"]:
        raise ValueError("Selection changed")
    if cpu2:
        rows = rows[:2]
    output = plan_path.parent / ("cpu2.jsonl" if cpu2 else "predictions.jsonl")
    if output.exists():
        raise ValueError("Never retry or overwrite this diagnostic")
    lock = Path("outputs/handoff/mac-model.lockdir")
    if not cpu2:
        if shutil.disk_usage(".").free < 60 * 2**30:
            raise RuntimeError("Disk floor reached")
        lock.mkdir()
        atomic_json(
            lock / "owner.json",
            {
                "session": "ENG",
                "job": "T-001",
                "pid": os.getpid(),
                "started_at": timestamp(),
            },
        )
    try:
        settings = {"root": str(root), "plan": plan, "cpu2": cpu2}
        metadata = {
            "ticket": "T-001",
            "mode": "CPU2-no-model" if cpu2 else "gold-train-fit",
            "samples": len(rows),
            "plan_sha256": digest(plan_path),
            "config": CONFIG,
            "platform": "Mac MLX4bit",
            "status": "starting",
        }
        watchdog = HardWatchdog(DFitSample, settings)
        with RunStore(output, metadata, [r["id"] for r in rows]) as store:
            run_guarded_samples(rows, store, watchdog, output.with_suffix(".watchdog"))
            store.update_metadata(
                {"status": "complete", "model_load_seconds": watchdog.load_seconds}
            )
    finally:
        if not cpu2:
            owner = json.loads((lock / "owner.json").read_text())
            if owner.get("pid") != os.getpid() or owner.get("job") != "T-001":
                raise RuntimeError("Mac lock owner changed")
            atomic_json(
                Path("outputs/handoff/mac-model.json"),
                {**owner, "status": "released", "finished_at": timestamp()},
            )
            (lock / "owner.json").unlink()
            lock.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["prepare", "cpu2", "infer"])
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    if args.mode == "prepare":
        plan = prepare(args.root, args.output)
        print(
            json.dumps(
                {
                    "prepared": plan["samples"],
                    "model_identity": plan["model_identity"]["manifest_sha256"],
                }
            )
        )
    else:
        infer(args.root, args.output / "plan.json", cpu2=args.mode == "cpu2")


if __name__ == "__main__":
    main()
