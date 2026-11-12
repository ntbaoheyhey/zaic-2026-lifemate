"""Offline Solution 2 entrypoint using the measured Qwen3-2507 I10 handler."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from submission_entrypoint import input_layout, runtime_config, runtime_root
from submission_runtime import HardWatchdog, run_guarded_samples
from v20_g1_evaluate import G1AudioSample, sha, verify_files, verify_fit_checkpoint

from lifemate.asr import audio_path, audio_references
from lifemate.data import read_jsonl
from lifemate.run_io import RunStore

BASE = "Qwen/Qwen3-4B-Instruct-2507"
TRANSFORM = "untied-merge-cache-i10"


def contained(root, name):
    root = Path(root).resolve()
    path = (root / name).resolve()
    if (
        Path(name).is_absolute()
        or ".." in Path(name).parts
        or not path.is_relative_to(root)
    ):
        raise ValueError("Release path escapes its root")
    return path


def verify_release(directory, *, weights=True):
    directory = Path(directory).resolve()
    release = json.loads((directory / "release.json").read_text())
    if (
        release.get("base_model") != BASE
        or release.get("inference_transform") != TRANSFORM
        or release.get("watchdog_seconds") != 30
        or release.get("context_limit") != 16384
        or release.get("format") != "v21-solution2"
    ):
        raise ValueError("Unsupported Solution 2 inference contract")
    verify_files(directory, release["source_sha256"])
    # Bind the executing package, not just a second verified copy on disk.
    if Path(__file__).resolve() != contained(
        directory, "package/scripts/v21_release.py"
    ):
        raise ValueError("Run the entrypoint from the verified release package")
    if not weights:
        return release, None
    if release.get("status") != "sealed" or not release.get("best_id"):
        raise ValueError("Release has no sealed promoted BEST weights")
    spec_path = contained(directory, "model-spec.json")
    if sha(spec_path) != release["model_spec_sha256"]:
        raise ValueError("Selected checkpoint specification changed")
    spec = json.loads(spec_path.read_text())
    cfg = runtime_config(spec["controller"])
    if (
        spec.get("inference_transform") != TRANSFORM
        or spec.get("alpha") not in (0.35, 0.5, 0.7, 0.75, 1.0)
        or cfg["timeout"] != 30
        or cfg["context_limit"] != 16384
        or cfg["controller"] != "native"
        or cfg.get("fewshot_token_budget") != 0
    ):
        raise ValueError("Selected checkpoint changed the measured I10 contract")
    base = contained(directory, "package/models/llm")
    training = contained(directory, "package/models/training")
    asr = contained(directory, "package/models/asr")
    verify_fit_checkpoint(training, base, spec)
    verify_files(asr, spec["asr_sha256"])
    model_cfg = json.loads((base / "config.json").read_text())
    if model_cfg.get("model_type") != "qwen3":
        raise ValueError("Solution 2 requires the Qwen3-2507 architecture")
    return release, spec


def visible_rows(layout, root, *, limit=None):
    rows = read_jsonl(layout["input"])
    ids = [row["id"] for row in rows]
    if (
        not ids
        or len(ids) != len(set(ids))
        or any(
            not isinstance(sid, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", sid)
            for sid in ids
        )
    ):
        raise ValueError("Require distinct safe input identifiers")
    for row in rows:
        if set(row) - {"id", "context", "history", "audio"}:
            raise ValueError("Audio input contains supervision or unknown fields")
        for turn in row.get("history", []):
            if {"label", "final_state"} & turn.keys() or (
                turn.get("role") == "user" and {"text", "audio_text"} & turn.keys()
            ):
                raise ValueError("Historical speech must use audio without gold text")
        for reference in audio_references(row):
            audio_path(root, layout["split"], reference)
    return rows if limit is None else rows[:limit]


def settings_for(directory, root, split, spec):
    directory = Path(directory).resolve()
    return {
        "root": str(root),
        "split": split,
        "model": str(contained(directory, "package/models/llm")),
        "asr_model": str(contained(directory, "package/models/asr")),
        "training": str(contained(directory, "package/models/training")),
        "fit_spec": spec,
        "config": runtime_config(spec["controller"]),
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "fewshot": None,
        "initial_state_hashes": None,
    }


def check_runtime(release):
    import torch

    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise ValueError("Expose exactly one CUDA GPU")
    for name, expected in release["packages"].items():
        # The measured torch pin omits the CUDA wheel suffix.
        actual = importlib.metadata.version(name).split("+")[0]
        if actual != expected:
            raise ValueError("Release dependency differs from measurement: " + name)


def run(directory, input_directory, output, *, split=None, structure_only=False):
    os.environ.update(
        HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false"
    )
    release, spec = verify_release(directory, weights=not structure_only)
    input_directory, output = Path(input_directory).resolve(), Path(output).resolve()
    if output.is_relative_to(input_directory):
        raise ValueError("Output must be outside the official input")
    layout = input_layout(input_directory, split)
    root = runtime_root(layout, output.parent / ".runtime-input")
    rows = visible_rows(layout, root, limit=3 if structure_only else None)
    if structure_only:
        if len(rows) != 3:
            raise ValueError("CPU structural smoke requires three input samples")
        return {
            "structural_smoke": "PASS",
            "samples": 3,
            "model_loaded": False,
            "predictions_written": False,
            "weights_sealed": release["status"] == "sealed",
        }
    check_runtime(release)
    if output.exists() or output.with_suffix(".run.json").exists():
        raise ValueError("Never overwrite or repeat predictions")
    settings = settings_for(directory, root, layout["split"], spec)
    # The same handler merges the LLM before ASR allocation, checks actual
    # LLM<5B/total<6B, resets the prefix cache, and creates one ToolEnv per sample.
    watchdog = HardWatchdog(G1AudioSample, settings, seconds=30, startup=1200)
    ids = [row["id"] for row in rows]
    metadata = {
        "mode": "live-audio",
        "status": "running",
        "samples": len(ids),
        "release_sha256": sha(Path(directory) / "release.json"),
        "spec_sha256": release["model_spec_sha256"],
        "best_id": release["best_id"],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with RunStore(output, metadata, ids, resume=False) as store:
        run_guarded_samples(rows, store, watchdog, output.with_suffix(".watchdog"))
        store.update_metadata(
            {"status": "complete", "model_load_seconds": watchdog.load_seconds}
        )
    return {"status": "complete", "samples": len(ids)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--release", type=Path, default=Path(__file__).resolve().parents[2]
    )
    parser.add_argument(
        "--input", type=Path, default=os.environ.get("LIFEMATE_DATA_ROOT")
    )
    parser.add_argument("--output", type=Path, default=Path("/result/submission.jsonl"))
    parser.add_argument("--split", choices=("train", "public_test", "private_test"))
    parser.add_argument("--structure-only", action="store_true")
    args = parser.parse_args()
    if args.input is None:
        parser.error("Set --input or LIFEMATE_DATA_ROOT")
    print(
        json.dumps(
            run(
                args.release,
                args.input,
                args.output,
                split=args.split,
                structure_only=args.structure_only,
            )
        )
    )


if __name__ == "__main__":
    main()
