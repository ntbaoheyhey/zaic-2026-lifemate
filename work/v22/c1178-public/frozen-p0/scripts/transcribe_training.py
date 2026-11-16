"""Resumable, train-only ASR preparation; no ToolEnv, labels or gold fallback.

Each audio result is committed atomically before proceeding. The checkpoint is
authoritative; the plain transcript mapping can be regenerated after a crash.
This offline preparation cache is never used to hide live-inference ASR time.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

from build_trajectories import verify_selection

from lifemate.asr import audio_path, audio_references, load_asr
from lifemate.data import checkpoint_manifest, select_rows
from lifemate.run_io import atomic_json, timestamp


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def model_fingerprints(model):
    """Bind ASR preparation to actual local weights, config and tokenizer bytes."""
    model = Path(model)
    files = sorted(
        p
        for p in model.iterdir()
        if p.is_file()
        and (
            p.suffix in {".safetensors", ".json", ".jinja", ".model"}
            or p.name in {"vocab.txt", "merges.txt"}
        )
    )
    if not any(p.suffix == ".safetensors" for p in files):
        raise ValueError("ASR checkpoint has no local safetensors weights")
    return {p.name: digest(p) for p in files}


def training_selection(root, manifest_path, original_path):
    original = json.loads(original_path.read_text())
    prepared = json.loads(manifest_path.read_text())
    if prepared.get("provenance", {}).get("original_manifest_sha256") != digest(
        original_path
    ):
        raise ValueError("Prepared partition differs from original split")
    if digest(root / "train/train.jsonl") != original["dataset_sha256"]:
        raise ValueError("Training dataset hash mismatch")
    rows = select_rows(root, "train", manifest_path, "train") + select_rows(
        root, "train", manifest_path, "train-heldout"
    )
    verify_selection(prepared, original, rows)
    references = list(
        dict.fromkeys(ref for row in rows for ref in audio_references(row))
    )
    return references, len(rows)


def prepare_provenance(root, manifest, original, model, language, references, samples):
    model_info = checkpoint_manifest(model)
    allowed = json.loads(Path("configs/models.json").read_text())["qwen3-asr"]
    if any(model_info.get(key) != allowed[key] for key in ("repo_id", "revision")):
        raise ValueError("ASR model must be the pinned, allowlisted MLX checkpoint")
    return {
        "kind": "original-train-only ASR preparation, not live latency",
        "root": str(root),
        "samples": samples,
        "audio_files": len(references),
        "manifest_sha256": digest(manifest),
        "original_manifest_sha256": digest(original),
        "dataset_sha256": digest(root / "train/train.jsonl"),
        "model_path": str(model),
        "model": model_info,
        "model_sha256": model_fingerprints(model),
        "language": language,
        "backend": "mlx",
        "source_sha256": {
            str(p): digest(p)
            for p in [
                Path(__file__).resolve(),
                Path("scripts/build_trajectories.py"),
                *sorted(Path("src/lifemate").glob("*.py")),
            ]
        },
        "audio_sha256": {
            ref: digest(audio_path(root, "train", ref)) for ref in references
        },
    }


def validate_records(records, references):
    if not isinstance(records, list) or len(records) > len(references):
        raise ValueError("Invalid ASR checkpoint length")
    for record, reference in zip(records, references, strict=False):
        if (
            record.get("audio") != reference
            or not isinstance(record.get("text"), str)
            or not record["text"].strip()
            or not isinstance(record.get("elapsed_seconds"), (int, float))
            or record["elapsed_seconds"] < 0
        ):
            raise ValueError("Invalid, duplicate or out-of-order ASR checkpoint")


def transcribe_resumable(
    output_dir, expected, references, resolve_audio, factory, resume
):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    checkpoint = output_dir / "checkpoint.json"
    transcripts = output_dir / "transcripts.json"
    with (output_dir / "writer.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if checkpoint.exists():
            if not resume:
                raise ValueError("ASR output exists; explicit --resume required")
            state = json.loads(checkpoint.read_text())
            if state.get("provenance") != expected:
                raise ValueError("ASR resume provenance mismatch")
            validate_records(state.get("records"), references)
        else:
            if transcripts.exists():
                raise ValueError("Orphan transcripts cannot be resumed")
            state = {
                "provenance": expected,
                "created_at": timestamp(),
                "status": "running",
                "records": [],
                "loads": [],
            }
            atomic_json(checkpoint, state)
        # Regenerate only the derived mapping, never discard committed results.
        mapping = {r["audio"]: r["text"] for r in state["records"]}
        atomic_json(transcripts, mapping)
        if len(state["records"]) < len(references):
            started = time.monotonic()
            backend = factory()
            state["loads"].append(
                {"at": timestamp(), "seconds": round(time.monotonic() - started, 4)}
            )
            state["status"] = "running"
            atomic_json(checkpoint, state)
            for reference in references[len(state["records"]) :]:
                started = time.monotonic()
                text = backend.transcribe(resolve_audio(reference))
                if not isinstance(text, str) or not text.strip():
                    raise ValueError("Empty ASR result; no gold fallback")
                record = {
                    "audio": reference,
                    "text": text.strip(),
                    "elapsed_seconds": round(time.monotonic() - started, 4),
                }
                state["records"].append(record)
                atomic_json(checkpoint, state)
                mapping[reference] = record["text"]
                atomic_json(transcripts, mapping)
                if len(mapping) % 50 == 0 or len(mapping) == len(references):
                    print(
                        f"ASR {len(mapping)}/{len(references)} audio files", flush=True
                    )
        state.update(status="complete", completed_at=timestamp())
        atomic_json(checkpoint, state)
        return {
            "status": state["status"],
            "audio_files": len(state["records"]),
            "asr_seconds": round(
                sum(r["elapsed_seconds"] for r in state["records"]), 4
            ),
            "output": str(transcripts),
            "g3_passed": False,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--original-manifest", default="outputs/splits.json", type=Path)
    parser.add_argument("--asr-model", required=True, type=Path)
    parser.add_argument("--language", default="Vietnamese")
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if not args.output_dir.resolve().is_relative_to(Path("outputs").resolve()):
        parser.error("Training ASR artifacts must remain in gitignored outputs/")
    root, model = args.root.resolve(), args.asr_model.resolve()
    references, samples = training_selection(
        root, args.manifest, args.original_manifest
    )
    expected = prepare_provenance(
        root,
        args.manifest,
        args.original_manifest,
        model,
        args.language,
        references,
        samples,
    )
    os.environ["HF_HUB_OFFLINE"] = os.environ["TRANSFORMERS_OFFLINE"] = "1"
    report = transcribe_resumable(
        args.output_dir,
        expected,
        references,
        lambda ref: audio_path(root, "train", ref),
        lambda: load_asr("mlx", model, args.language),
        args.resume,
    )
    report.update(
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        provenance=expected,
    )
    atomic_json(args.output_dir / "report.json", report)
    print(json.dumps({k: v for k, v in report.items() if k != "provenance"}))


if __name__ == "__main__":
    main()
