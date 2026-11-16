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
    for name in ("infer", "evaluate"):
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
        if name == "infer":
            p.add_argument(
                "--split",
                choices=["train", "public_test", "private_test"],
                default="train",
            )
            p.add_argument("--backend", choices=["mlx", "transformers"], default="mlx")
            p.add_argument(
                "--model",
                required=True,
                help="Pinned local model directory recommended",
            )
            p.add_argument(
                "--transcripts",
                help="JSON mapping relative audio path to local ASR text; otherwise train gold mode",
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
    split_name = args.split if args.command == "infer" else "train"
    rows = select_rows(root, split_name, args.manifest, args.partition, args.limit)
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
    transcripts = (
        json.loads(Path(args.transcripts).read_text()) if args.transcripts else None
    )
    # Fail before loading model / opening any environment if a transcript is missing.
    inputs = [make_input(row, split_name, transcripts) for row in rows]
    output = Path(args.output)
    trace_path = output.with_suffix(".traces.jsonl")
    meta_path = output.with_suffix(".run.json")
    if any(p.exists() for p in (output, trace_path, meta_path)):
        parser.error(
            "Output already exists; use a new run filename (no silent overwrite/resume)."
        )
    from .agent import run_agent
    from .backends import load_backend

    loaded = time.monotonic()
    backend = load_backend(args.backend, args.model, args.context_limit)
    load_seconds = time.monotonic() - loaded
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
            "mode": "gold-transcript-train-diagnostic"
            if transcripts is None
            else "local-asr-transcripts",
            "config": vars(args),
            "commit": commit,
            "working_tree_dirty": dirty,
            "source_sha256": source_hashes,
            "model_load_seconds": round(load_seconds, 3),
            "samples": len(rows),
            "dataset_sha256": hashlib.sha256(
                (root / split_name / f"{split_name}.jsonl").read_bytes()
            ).hexdigest(),
            "deadline_note": "cooperative token deadline; prefill/kernel can overrun; not a submission Docker",
        },
    )
    with (
        output.open("x", encoding="utf-8") as fout,
        trace_path.open("x", encoding="utf-8") as traceout,
    ):
        for i, (row, item) in enumerate(zip(rows, inputs), 1):
            env = runtime.ToolEnv(split_name, row["id"], root=root)  # one session only
            pred, trace = run_agent(
                item,
                catalog,
                env,
                backend,
                args.max_steps,
                args.timeout,
                args.max_tokens,
            )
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


if __name__ == "__main__":
    main()
