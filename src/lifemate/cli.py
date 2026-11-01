from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

from .data import (
    build_manifest,
    checkpoint_manifest,
    declared_budget,
    load_runtime,
    make_input,
    read_jsonl,
    select_rows,
    tools_from_catalog,
    write_json,
)


def main():
    parser = argparse.ArgumentParser(description="LifeMate local development baseline")
    sub = parser.add_subparsers(dest="command", required=True)
    split = sub.add_parser(
        "split",
        help="Create deterministic train/dev/validation manifest from train labels",
    )
    split.add_argument(
        "--root",
        default=os.getenv("LIFEMATE_DATA_ROOT"),
        required=not bool(os.getenv("LIFEMATE_DATA_ROOT")),
    )
    split.add_argument("--output", default="outputs/splits.json")
    split.add_argument("--seed", type=int, default=2026)
    for name in ("infer", "evaluate", "transcribe", "asr-evaluate"):
        p = sub.add_parser(name)
        p.add_argument(
            "--root",
            default=os.getenv("LIFEMATE_DATA_ROOT"),
            required=not bool(os.getenv("LIFEMATE_DATA_ROOT")),
        )
        p.add_argument("--manifest")
        p.add_argument(
            "--partition", choices=["train", "dev", "validation"], default="dev"
        )
        p.add_argument("--limit", type=int)
        p.add_argument("--output", required=True)
        if name in {"transcribe", "asr-evaluate"}:
            if name == "asr-evaluate":
                p.add_argument("--transcripts", required=True)
            if name == "transcribe":
                p.add_argument(
                    "--split",
                    choices=["train", "public_test", "private_test"],
                    default="train",
                )
                p.add_argument("--asr-model", required=True)
                p.add_argument("--asr-language", default="Vietnamese")
                p.add_argument(
                    "--asr-backend", choices=["mlx", "transformers"], default="mlx"
                )
            continue
        if name == "infer":
            p.add_argument(
                "--split",
                choices=["train", "public_test", "private_test"],
                default="train",
            )
            p.add_argument("--backend", choices=["mlx", "transformers"], default="mlx")
            p.add_argument(
                "--controller",
                choices=["baseline", "batch-reference", "batch-turns"],
                default="baseline",
                help="baseline is the best measured audio control; batch variants are experimental",
            )
            p.add_argument(
                "--model",
                required=True,
                help="Pinned local model directory recommended",
            )
            p.add_argument(
                "--transcripts",
                help="JSON mapping relative audio path to local ASR text; otherwise train gold mode",
            )
            p.add_argument(
                "--asr-model",
                help="Transcribe all user audio live, including history; mutually exclusive with --transcripts",
            )
            p.add_argument("--asr-language", default="Vietnamese")
            p.add_argument(
                "--asr-backend", choices=["mlx", "transformers"], default="mlx"
            )
            p.add_argument("--timeout", type=float, default=30)
            p.add_argument("--max-steps", type=int, default=10)
            p.add_argument("--max-tokens", type=int, default=256)
            p.add_argument("--context-limit", type=int, default=16384)
        else:
            p.add_argument("--predictions", required=True)
            p.add_argument("--traces")
    args = parser.parse_args()
    root = Path(args.root).expanduser().resolve()
    if args.command == "split":
        path = root / "train/train.jsonl"
        result = build_manifest(
            read_jsonl(path), hashlib.sha256(path.read_bytes()).hexdigest(), args.seed
        )
        write_json(args.output, result)
        print(json.dumps(result["counts"]), "->", args.output)
        return
    split_name = args.split if args.command in {"infer", "transcribe"} else "train"
    rows = select_rows(root, split_name, args.manifest, args.partition, args.limit)
    if args.command == "asr-evaluate":
        from .asr import evaluate_asr_train

        result = evaluate_asr_train(
            rows, json.loads(Path(args.transcripts).read_text())
        )
        write_json(args.output, result)
        print(
            json.dumps(
                {k: v for k, v in result.items() if k != "details"},
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    if args.command == "transcribe":
        run_transcription(args, rows, root, split_name)
        return
    catalog = tools_from_catalog(root, split_name)
    if args.command == "evaluate":
        from .evaluate import evaluate_train

        predictions = read_jsonl(args.predictions)
        traces = {r["id"]: r for r in read_jsonl(args.traces)} if args.traces else None
        result = evaluate_train(
            rows, predictions, catalog, load_runtime(root, "train"), root, traces
        )
        write_json(args.output, result)
        print(
            json.dumps(
                {k: v for k, v in result.items() if k != "details"},
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    if (
        args.timeout <= 0
        or args.max_steps < 1
        or not 1 <= args.max_tokens < args.context_limit <= 16384
    ):
        parser.error("Invalid timeout, max-steps or token budget.")
    model_path = Path(args.model).expanduser().resolve()
    if not model_path.is_dir():
        parser.error(
            "Download a pinned checkpoint first; --model must be a local directory."
        )
    args.model = str(model_path)
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    if args.asr_model and args.transcripts:
        parser.error("Use live --asr-model OR --transcripts, not both.")
    if split_name != "train" and not (args.asr_model or args.transcripts):
        parser.error(
            "Public/private inference requires live ASR or predicted transcripts."
        )
    asr_path = Path(args.asr_model).expanduser().resolve() if args.asr_model else None
    if asr_path and not asr_path.is_dir():
        parser.error("--asr-model must be a local checkpoint directory.")
    if asr_path:
        validate_audio_inputs(rows, root, split_name)
    budget = declared_budget(model_path, asr_path)
    transcripts = (
        json.loads(Path(args.transcripts).read_text()) if args.transcripts else None
    )
    # Fail before loading model / opening any environment if a transcript is missing.
    if not asr_path:
        # Preflight only; the model will never receive the raw labeled row.
        for row in rows:
            make_input(row, split_name, transcripts)
    output = Path(args.output)
    trace_path = output.with_suffix(".traces.jsonl")
    meta_path = output.with_suffix(".run.json")
    asr_output = output.with_suffix(".asr.json")
    if any(p.exists() for p in (output, trace_path, meta_path, asr_output)):
        parser.error(
            "Output already exists; use a new run filename (no silent overwrite/resume)."
        )
    from .backends import load_backend
    from .pipeline import run_sample

    loaded = time.monotonic()
    backend = load_backend(args.backend, args.model, args.context_limit)
    load_seconds = time.monotonic() - loaded
    asr = None
    asr_load_seconds = 0.0
    if asr_path:
        from .asr import load_asr

        loaded = time.monotonic()
        asr = load_asr(args.asr_backend, asr_path, args.asr_language)
        asr_load_seconds = time.monotonic() - loaded
    runtime = load_runtime(root, split_name)
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
        dirty = bool(
            subprocess.check_output(
                ["git", "status", "--porcelain"], text=True, stderr=subprocess.DEVNULL
            ).strip()
        )
    except (OSError, subprocess.CalledProcessError):
        commit = None
        dirty = None
    source_hashes = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(Path(__file__).parent.glob("*.py"))
    }
    write_json(
        meta_path,
        {
            "mode": "live-audio"
            if asr
            else "gold-transcript-train-diagnostic"
            if transcripts is None
            else "local-asr-transcripts",
            "config": vars(args),
            "commit": commit,
            "working_tree_dirty": dirty,
            "source_sha256": source_hashes,
            "model_load_seconds": round(load_seconds, 3),
            "asr_load_seconds": round(asr_load_seconds, 3),
            "models": budget,
            "samples": len(rows),
            "dataset_sha256": hashlib.sha256(
                (root / split_name / f"{split_name}.jsonl").read_bytes()
            ).hexdigest(),
            "deadline_note": "live-audio timing includes all user-history ASR; model load separate; cooperative deadline, no hard GPU watchdog",
        },
    )
    with (
        output.open("x", encoding="utf-8") as fout,
        trace_path.open("x", encoding="utf-8") as traceout,
    ):
        all_transcripts = {}
        for i, row in enumerate(rows, 1):
            env = runtime.ToolEnv(split_name, row["id"], root=root)  # one session only
            pred, trace, mapping = run_sample(
                row,
                split_name,
                root,
                catalog,
                env,
                backend,
                max_steps=args.max_steps,
                timeout=args.timeout,
                max_tokens=args.max_tokens,
                asr=asr,
                transcripts=transcripts,
                controller=args.controller,
            )
            if mapping:
                all_transcripts.update(mapping)
                write_json(asr_output, all_transcripts)
            fout.write(json.dumps({"id": row["id"], **pred}, ensure_ascii=False) + "\n")
            fout.flush()
            traceout.write(
                json.dumps({"id": row["id"], **trace}, ensure_ascii=False) + "\n"
            )
            traceout.flush()
            print(
                f"{i}/{len(rows)} {row['id']}: {len(pred['tool_calls'])} calls, {trace['stop_reason']}, {trace['elapsed_seconds']:.2f}s",
                flush=True,
            )


def validate_audio_inputs(rows, root, split):
    from .asr import audio_path, audio_references

    for row in rows:
        for relative in audio_references(row):
            audio_path(root, split, relative)


def run_transcription(args, rows, root, split):
    from .asr import load_asr, transcribe_row

    model_path = Path(args.asr_model).expanduser().resolve()
    output = Path(args.output)
    trace_path = output.with_suffix(".segments.jsonl")
    meta_path = output.with_suffix(".run.json")
    if not model_path.is_dir():
        raise ValueError("Download a local ASR checkpoint first.")
    if any(p.exists() for p in (output, trace_path, meta_path)):
        raise ValueError("Output exists; choose a fresh filename.")
    validate_audio_inputs(rows, root, split)
    os.environ["HF_HUB_OFFLINE"] = os.environ["TRANSFORMERS_OFFLINE"] = "1"
    loaded = time.monotonic()
    backend = load_asr(args.asr_backend, model_path, args.asr_language)
    write_json(
        meta_path,
        {
            "config": vars(args),
            "samples": len(rows),
            "asr_load_seconds": round(time.monotonic() - loaded, 3),
            "model": checkpoint_manifest(model_path),
            "dataset_sha256": hashlib.sha256(
                (root / split / f"{split}.jsonl").read_bytes()
            ).hexdigest(),
            "note": "offline ASR-only diagnostic; no total agent deadline",
        },
    )
    mapping = {}
    with trace_path.open("x", encoding="utf-8") as fout:
        for i, row in enumerate(rows, 1):
            pred, segments = transcribe_row(row, root, split, backend)
            mapping.update(pred)
            write_json(output, mapping)
            fout.write(
                json.dumps({"id": row["id"], "segments": segments}, ensure_ascii=False)
                + "\n"
            )
            fout.flush()
            print(
                f"{i}/{len(rows)}: {len(segments)} audio files transcribed", flush=True
            )


if __name__ == "__main__":
    main()
