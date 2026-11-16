"""Screen frozen ASR entity budgets on MLX with a shared slot and one-hour cap."""

import argparse
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from asr_eval import model_identity
from autopilot_state import atomic_write, now
from cuda_latency import digest
from research_asr_context import verify_input

from lifemate.asr import MLXASR
from lifemate.environment_context import pack_entity_context


def verify_mlx_inputs(bundle):
    """Verify exactly the used inputs; old Kaggle adapter copies may be tombstoned."""
    manifest = json.loads((bundle / "research-manifest.json").read_text())[
        "files_sha256"
    ]
    requests = json.loads((bundle / "requests.json").read_text())
    required = {"config.json", "requests.json", "models.json"}
    required.update(row["audio"] for row in requests)
    for name in required:
        path = (bundle / name).resolve()
        if not path.is_relative_to(bundle.resolve()) or not path.is_file():
            raise ValueError("Missing or escaping MLX input")
        if manifest.get(name) != digest(path):
            raise ValueError("MLX input hash differs from frozen manifest")


def worker(args):
    verify_mlx_inputs(args.bundle)
    verify_input(args.bundle)
    identity = model_identity(args.model)
    args.output.mkdir(parents=True, exist_ok=False)
    record = {
        "status": "loading",
        "created": now(),
        "session": "R",
        "platform": "mac-mlx",
        "partition": "train-heldout",
        "samples": args.samples,
        "completed": 0,
        "context_budgets": [0, 100, 200],
        "input_manifest_sha256": digest(args.bundle / "research-manifest.json"),
        "model": identity,
        "source_sha256": digest(__file__),
        "packages": {
            n: importlib.metadata.version(n)
            for n in ("mlx", "mlx-audio", "transformers", "tokenizers")
        },
        "agent_quality_measured": False,
        "kaggle_confirmation_required": True,
    }
    atomic_write(args.output / "run.json", record)
    backend = MLXASR(args.model)
    tokenizer = backend.model._tokenizer
    requests = json.loads((args.bundle / "requests.json").read_text())[: args.samples]
    started = time.monotonic()
    record["status"] = "running"
    with (args.output / "predictions.jsonl").open("x") as handle:
        for request in requests:
            row = {k: request[k] for k in ("audio", "source_id")}
            row["arms"] = {}
            cache = {}
            for name, budget in (("asr2", 0), ("context100", 100), ("context200", 200)):
                context = (
                    pack_entity_context(request["entities"], tokenizer, budget)
                    if budget
                    else ""
                )
                tokens = len(tokenizer.encode(context, add_special_tokens=False))
                assert tokens <= budget
                if context not in cache:
                    tick = time.monotonic()
                    transcript = backend.transcribe(
                        args.bundle / request["audio"], context=context
                    )
                    cache[context] = {
                        "text": transcript,
                        "seconds": time.monotonic() - tick,
                    }
                row["arms"][name] = {**cache[context], "context_tokens": tokens}
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.flush()
            record["completed"] += 1
            record["elapsed_seconds"] = time.monotonic() - started
            atomic_write(args.output / "run.json", record)
    record.update(
        status="complete", predictions_sha256=digest(args.output / "predictions.jsonl")
    )
    atomic_write(args.output / "run.json", record)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--model", type=Path, default=Path("models/v7-b-asr2-8bit-01"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--samples", type=int, choices=(2, 350), default=350)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(args)
        return
    if args.output.exists():
        raise ValueError("Preserve previous output; choose a fresh directory")
    if shutil.disk_usage(".").free < 120 * 2**30:
        raise RuntimeError("Mac model runs require at least120GiB free")
    handoff = Path("outputs/handoff")
    lock = handoff / "mac-model.lockdir"
    lock.mkdir()
    try:
        if (handoff / "disk-cleanup.lockdir").exists():
            raise RuntimeError("Disk cleanup owns the shared Mac slot")
        stamp = now()
        atomic_write(
            handoff / "mac-model.json",
            {
                "session": "R",
                "job": args.output.name,
                "pid": os.getpid(),
                "started_at": stamp,
                "status": "running",
                "command": "scripts/research_asr_context_mlx.py",
                "expected_end": (
                    datetime.fromisoformat(stamp) + timedelta(hours=1)
                ).isoformat(),
            },
        )
        command = [sys.executable, __file__, *sys.argv[1:], "--worker"]
        try:
            result = subprocess.run(command, timeout=3500, check=False)
            if result.returncode:
                raise RuntimeError(f"MLX worker failed: {result.returncode}")
        except BaseException:
            path = args.output / "run.json"
            if path.exists():
                record = json.loads(path.read_text())
                record.update(status="failed-or-budget-exhausted", finished_at=now())
                atomic_write(path, record)
            raise
    finally:
        atomic_write(
            handoff / "mac-model.json",
            {
                "session": "R",
                "job": args.output.name,
                "status": "released",
                "finished_at": now(),
            },
        )
        lock.rmdir()


if __name__ == "__main__":
    main()
