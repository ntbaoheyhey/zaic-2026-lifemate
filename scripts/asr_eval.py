"""Resumable ASR-only dev-A runs; scoring happens after model-visible inference."""

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import subprocess
import time
from pathlib import Path

from asr_slot_audit import check_selection
from audio_gap import asr_measurements
from autopilot_state import locked, now
from count_model_tensors import audit, read_headers

from lifemate.asr import MLXASR, audio_path, audio_references, visible_asr_context
from lifemate.data import select_rows, tools_from_catalog
from lifemate.run_io import atomic_json


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def model_identity(directory):
    directory = Path(directory)
    if directory.is_absolute() or not directory.resolve().is_relative_to(
        Path("models").resolve()
    ):
        raise ValueError("Model must be repository-relative under models/")
    allowed = json.loads(Path("configs/models.json").read_text())["qwen3-asr"]
    manifest = json.loads((directory / "download-manifest.json").read_text())
    valid_pins = {
        (allowed["repo_id"], allowed["revision"]),
        (allowed["base_model"], allowed["base_revision"]),
    }
    if (manifest.get("repo_id"), manifest.get("revision")) not in valid_pins:
        raise ValueError("ASR model is not an allowlisted pinned checkpoint")
    if manifest.get("base_parameter_count") != allowed["base_parameter_count"]:
        raise ValueError("ASR parameter declaration differs from allowlist")
    config = json.loads((directory / "config.json").read_text())
    if config.get("quantization", config.get("quantization_config")):
        params = audit(directory)["conservative_elements_including_auxiliary"]
    else:
        tensors, _ = read_headers(directory)
        params = sum(math.prod(t["shape"]) for t in tensors.values())
    if params >= 6_000_000_000:
        raise ValueError("ASR tensor count exceeds inference limit")
    files = {
        p.name: digest(p)
        for p in sorted(directory.iterdir())
        if p.is_file() and p.suffix in {".json", ".safetensors", ".txt"}
    }
    return {
        "path": str(directory),
        "manifest": manifest,
        "files_sha256": files,
        "tensor_parameters_conservative": params,
    }


def transcribe_sample(
    row, root, backend, catalog, context_mode, context_budget_chars=2048
):
    segments, prior = [], []
    started = time.monotonic()
    for relative in audio_references(row):
        context = (
            visible_asr_context(row, catalog, prior, context_budget_chars)
            if context_mode == "visible"
            else ""
        )
        tick = time.monotonic()
        text = backend.transcribe(audio_path(root, "train", relative), context=context)
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Empty ASR output; no gold fallback")
        segments.append(
            {
                "audio": relative,
                "text": text,
                "elapsed_seconds": time.monotonic() - tick,
            }
        )
        prior.append(text)
    return {
        "id": row["id"],
        "asr_segments": segments,
        "asr_seconds": time.monotonic() - started,
    }


def prepare_run(directory, identity, resume):
    directory = Path(directory)
    meta_path, records_path = directory / "run.json", directory / "transcripts.json"
    if meta_path.exists():
        if not resume:
            raise ValueError("Output exists; use matching --resume or a new directory")
        meta = json.loads(meta_path.read_text())
        if meta["identity"] != identity:
            raise ValueError("Resume provenance mismatch")
        records = json.loads(records_path.read_text()) if records_path.exists() else []
        if [r["id"] for r in records] != identity["ids"][: len(records)]:
            raise ValueError("Resume records are not an exact selected prefix")
        return meta, records
    if directory.exists() and any(p.name != "writer.lock" for p in directory.iterdir()):
        raise ValueError("Output exists without provenance")
    directory.mkdir(parents=True, exist_ok=True)
    meta = {
        "identity": identity,
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "created": now(),
        "status": "running",
    }
    atomic_json(meta_path, meta)
    return meta, []


def asr_gate(control, candidate, precision_change=False):
    if (
        control["selection_sha256"] != candidate["selection_sha256"]
        or control["samples"] != candidate["samples"]
        or candidate["samples"] != 152
    ):
        raise ValueError("ASR gate needs the same full dev-A IDs")
    old, new = control["asr"], candidate["asr"]
    name_key = "name-or-other-text"
    old_recall, new_recall = (
        old["slots"][name_key]["recall_gold_present"],
        new["slots"][name_key]["recall_gold_present"],
    )
    checks = {
        "cer_reduced": new["surface"]["unique_audio"]["cer"]
        < old["surface"]["unique_audio"]["cer"],
        "name_recall_not_lower": old_recall is not None
        and new_recall is not None
        and new_recall >= old_recall,
        "p95_guard": precision_change
        or new["timing"]["per_sample_p95_seconds"]
        <= old["timing"]["per_sample_p95_seconds"] + 1,
        "all_turns_observed": not old["missing_turns"] and not new["missing_turns"],
    }
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "precision_timing_exception": precision_change,
        "note": "ASR filter only; promotion still needs full live agent audio.",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--root",
        default=os.getenv("LIFEMATE_DATA_ROOT"),
        required=not bool(os.getenv("LIFEMATE_DATA_ROOT")),
    )
    p.add_argument("--manifest", default="outputs/dev-ab.json")
    p.add_argument("--partition", choices=["dev-A"], default="dev-A")
    p.add_argument("--limit", type=int)
    p.add_argument("--model", default="models/qwen3-asr-0.6b-8bit")
    p.add_argument("--language", default="Vietnamese")
    p.add_argument("--max-tokens", type=int, default=256)
    p.add_argument("--context", choices=["none", "visible"], default="none")
    p.add_argument("--context-budget-chars", type=int, default=2048)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--control-summary")
    p.add_argument("--precision-change", action="store_true")
    args = p.parse_args()
    if args.context_budget_chars < 8:
        p.error("--context-budget-chars must be at least eight")
    if args.max_tokens <= 0:
        p.error("--max-tokens must be positive")
    output = Path(args.output_dir)
    if output.is_absolute() or not output.resolve().is_relative_to(
        Path("outputs").resolve()
    ):
        p.error("Raw transcripts must stay in repository-relative outputs/")
    manifest = json.loads(Path(args.manifest).read_text())
    original = json.loads(Path("outputs/splits.json").read_text())
    check_selection(manifest, original, "dev-A")
    canonical = json.loads(Path("outputs/dev-ab.json").read_text())["partitions"][
        "dev-A"
    ]
    if not set(manifest["partitions"]["dev-A"]) <= set(canonical):
        raise ValueError("ASR eval must not use dev-B or validation")
    rows = select_rows(args.root, "train", args.manifest, "dev-A", args.limit)
    catalog = tools_from_catalog(args.root, "train")
    ids = [r["id"] for r in rows]
    sources = [
        "scripts/asr_eval.py",
        "scripts/audio_gap.py",
        "scripts/asr_slot_audit.py",
        "src/lifemate/asr.py",
        "src/lifemate/data.py",
    ]
    identity = {
        "ids": ids,
        "dataset_sha256": manifest["dataset_sha256"],
        "manifest_sha256": digest(args.manifest),
        "catalog_sha256": digest(Path(args.root) / "train/train_tools_catalog.json"),
        "audio_sha256": {
            ref: digest(audio_path(args.root, "train", ref))
            for ref in sorted({ref for row in rows for ref in audio_references(row)})
        },
        "backend_source_sha256": digest(
            importlib.metadata.distribution("mlx-audio").locate_file(
                "mlx_audio/stt/models/qwen3_asr/qwen3_asr.py"
            )
        ),
        "selection_sha256": hashlib.sha256(json.dumps(ids).encode()).hexdigest(),
        "model": model_identity(args.model),
        "language": args.language,
        "max_tokens": args.max_tokens,
        "context": args.context,
        "context_budget_chars": args.context_budget_chars,
        "decoding": "greedy-temperature-0",
        "control_summary_sha256": digest(args.control_summary)
        if args.control_summary
        else None,
        "precision_change": args.precision_change,
        "source_sha256": {s: digest(s) for s in sources},
        "versions": {
            name: importlib.metadata.version(name)
            for name in ["mlx", "mlx-audio", "mlx-lm"]
        },
    }
    with locked(output / "writer"):
        meta, records = prepare_run(output, identity, args.resume)
        if meta["status"] == "completed":
            print(
                json.dumps(
                    {
                        "status": "already-completed",
                        "samples": len(records),
                        "output": str(output),
                    }
                )
            )
            return
        if len(records) < len(rows):
            tick = time.monotonic()
            backend = MLXASR(
                args.model, language=args.language or None, max_tokens=args.max_tokens
            )
            meta.setdefault("load_events", []).append(
                {"at": now(), "seconds": time.monotonic() - tick}
            )
            atomic_json(output / "run.json", meta)
            for row in rows[len(records) :]:
                records.append(
                    transcribe_sample(
                        row,
                        args.root,
                        backend,
                        catalog,
                        args.context,
                        args.context_budget_chars,
                    )
                )
                atomic_json(output / "transcripts.json", records)
                if len(records) % 20 == 0 or len(records) == len(rows):
                    print(
                        json.dumps({"completed": len(records), "samples": len(rows)}),
                        flush=True,
                    )
        measurement, _, _ = asr_measurements(rows, records, catalog)
        summary = {
            "kind": "asr-only",
            "samples": len(rows),
            "selection_sha256": identity["selection_sha256"],
            "asr": measurement,
            "config": {
                k: identity[k]
                for k in [
                    "language",
                    "max_tokens",
                    "context",
                    "context_budget_chars",
                    "decoding",
                ]
            },
            "model": args.model,
            "run_json": str(output / "run.json"),
        }
        if args.control_summary:
            summary["filter"] = asr_gate(
                json.loads(Path(args.control_summary).read_text()),
                summary,
                args.precision_change,
            )
        atomic_json(output / "summary.json", summary)
        meta.update(
            status="completed", completed_at=now(), completed_samples=len(records)
        )
        atomic_json(output / "run.json", meta)
        print(
            json.dumps(
                {
                    "status": "completed",
                    "samples": len(rows),
                    "cer": measurement["surface"]["unique_audio"]["cer"],
                    "wer": measurement["surface"]["unique_audio"]["wer"],
                    "filter": summary.get("filter"),
                    "output": str(output),
                }
            )
        )


if __name__ == "__main__":
    main()
