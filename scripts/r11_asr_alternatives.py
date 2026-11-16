"""Fixed TRAIN-only feasibility for one sampled local ASR alternative.

This does not implement beam n-best, select a transcript at inference, or change
the agent. References are read only by the separate offline diagnostic scorer.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

from r11_rationalize import digest
from render_fewshot_training import verify_paths

from lifemate.asr import audio_path, edit_distance, normalized_text
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp


def seed_for_audio(audio, seed=2026):
    """Stable per-audio sampling, independent of row order and private labels."""
    value = hashlib.sha256(f"{seed}:{audio}".encode()).digest()
    return int.from_bytes(value[:4], "big")


def decode_pair(model, path, audio, *, seed_setter, deadline, clock=time.monotonic):
    """Always retain greedy first; record raw empty/duplicate alternatives."""
    decoded = []
    for temperature in (0.0, 0.7):
        if clock() >= deadline:
            raise TimeoutError("ASR pair deadline exceeded before decode")
        if temperature:
            seed_setter(seed_for_audio(audio))
        started = clock()
        result = model.generate(
            str(path),
            language="Vietnamese",
            max_tokens=256,
            temperature=temperature,
            top_p=1.0,
            top_k=0,
            verbose=False,
        )
        elapsed = clock() - started
        if clock() >= deadline:
            raise TimeoutError("ASR pair deadline exceeded after decode")
        if not isinstance(result.text, str):
            raise TypeError("ASR result text must be a string")
        decoded.append({"text": result.text.strip(), "seconds": elapsed})
    greedy, sampled = decoded
    if not greedy["text"]:
        raise ValueError("Empty primary transcript; no reference fallback")
    distinct = bool(sampled["text"]) and normalized_text(
        sampled["text"]
    ) != normalized_text(greedy["text"])
    return {
        "audio": audio,
        "primary": greedy["text"],
        "raw_alternative": sampled["text"],
        "alternatives": [sampled["text"]] if distinct else [],
        "alternative_status": (
            "distinct" if distinct else "duplicate" if sampled["text"] else "empty"
        ),
        "primary_seconds": greedy["seconds"],
        "alternative_seconds": sampled["seconds"],
        "seed": seed_for_audio(audio),
    }


def score_pairs(records, references):
    """Oracle diagnostic only; never return selected text to the agent."""
    details = []
    for record in records:
        ref = normalized_text(references[record["audio"]])
        primary = normalized_text(record["primary"])
        alternative = normalized_text(record["raw_alternative"])
        p = edit_distance(ref.split(), primary.split())
        a = edit_distance(ref.split(), alternative.split())
        details.append(
            {
                "id": record["id"],
                "words": len(ref.split()),
                "primary_word_errors": p,
                "alternative_word_errors": a,
                "oracle_word_errors": min(p, a) if record["alternatives"] else p,
                "distinct": record["alternative_status"] == "distinct",
                "pair_seconds": record["primary_seconds"]
                + record["alternative_seconds"],
            }
        )
    words = sum(d["words"] for d in details)
    if not words:
        raise ValueError("Diagnostic requires nonempty references")
    primary_errors = sum(d["primary_word_errors"] for d in details)
    oracle_errors = sum(d["oracle_word_errors"] for d in details)
    return {
        "samples": len(details),
        "distinct": sum(d["distinct"] for d in details),
        "alternative_better": sum(
            d["distinct"] and d["alternative_word_errors"] < d["primary_word_errors"]
            for d in details
        ),
        "alternative_worse": sum(
            d["alternative_word_errors"] > d["primary_word_errors"] for d in details
        ),
        "primary_wer": primary_errors / words,
        "oracle_pair_wer": oracle_errors / words,
        "oracle_recovered_word_errors": primary_errors - oracle_errors,
        "details": details,
        "scope": "TRAIN feasibility and oracle diagnostic, not agent improvement",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_absolute():
        raise ValueError("Use a fresh relative output directory")
    plan = json.loads(args.plan.read_text())
    verify_paths(plan["input_sha256"])
    owner = json.loads(Path("outputs/handoff/mac-model.lockdir/owner.json").read_text())
    if owner.get("session") != "R" or owner.get("worker_pid") != os.getpid():
        raise RuntimeError("Run under the shared R Mac supervisor")
    if plan["decode"] != {
        "temperatures": [0.0, 0.7],
        "top_p": 1.0,
        "top_k": 0,
        "seed": 2026,
        "max_tokens": 256,
        "language": "Vietnamese",
    }:
        raise ValueError("Unexpected fixed decoding recipe")
    rows = {r["id"]: r for r in read_jsonl(Path("data/train/train.jsonl"))}
    original = json.loads(Path("outputs/splits.json").read_text())
    partition = json.loads(
        Path("outputs/p4-training-partition-01/manifest.json").read_text()
    )
    heldout = json.loads(
        Path("outputs/v8-r-agent-heldout-150-01/manifest.json").read_text()
    )
    ids = plan["ids"]
    allowed = set(partition["partitions"]["train"]) - set(heldout["ids"])
    if len(ids) != 16 or len(set(ids)) != 16 or not set(ids) <= allowed:
        raise ValueError("Feasibility IDs must be16 distinct TRAIN sources")
    if not set(ids) <= set(original["partitions"]["train"]):
        raise ValueError("Original split mismatch")
    if digest("data/train/train.jsonl") != original["dataset_sha256"]:
        raise ValueError("Dataset changed")
    # Model receives only the WAV path and fixed decode settings, never row data.
    import mlx.core as mx
    from mlx_audio.stt.utils import load_model

    model = load_model(Path(plan["model"]), strict=True)
    args.output.mkdir()
    records = []
    prediction = args.output / "pairs.jsonl"
    with prediction.open("x") as handle:
        for sid in ids:
            audio = rows[sid]["audio"]
            record = decode_pair(
                model,
                audio_path("data", "train", audio),
                audio,
                seed_setter=mx.random.seed,
                deadline=time.monotonic() + 30,
            )
            record["id"] = sid
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            records.append(record)
            print(
                f"{len(records)}/16 {sid}: {record['alternative_status']}", flush=True
            )
    references = {rows[sid]["audio"]: rows[sid]["audio_text"] for sid in ids}
    report = score_pairs(records, references)
    report.update(
        time=timestamp(),
        plan_sha256=digest(args.plan),
        pairs_sha256=digest(prediction),
        status="complete",
        next_gate=(
            "Actual paired agent screen required; this oracle cannot select text"
            if report["oracle_recovered_word_errors"] > 0
            else "Stop this fixed arm: no recovery observed on TRAIN16"
        ),
    )
    atomic_json(args.output / "report.json", report)
    print(json.dumps({k: v for k, v in report.items() if k != "details"}))


if __name__ == "__main__":
    main()
