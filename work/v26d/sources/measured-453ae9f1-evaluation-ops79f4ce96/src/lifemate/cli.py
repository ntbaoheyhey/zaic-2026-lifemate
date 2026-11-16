from __future__ import annotations

import argparse
import hashlib
import json
import math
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
            "--partition",
            choices=["train", "dev", "dev-A", "dev-B", "validation"],
            default="dev",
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
            p.add_argument("--no-prefix-cache", action="store_true")
            p.add_argument(
                "--controller",
                choices=["baseline", "batch-reference", "batch-turns", "native"],
                default="native",
                help="native C1 is the v4 score-selected default; baseline remains available",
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
                "--repair-env-arguments",
                metavar="RULES_JSON",
                help="Experimental: repair tool arguments using frozen rules and the sample's initial environment",
            )
            p.add_argument(
                "--asr-context-from-env",
                action="store_true",
                help="Experimental: hint live ASR with initial environment names, capped at 200 tokens",
            )
            p.add_argument(
                "--asr-backend", choices=["mlx", "transformers"], default="mlx"
            )
            p.add_argument(
                "--resume",
                action="store_true",
                help="Resume a train development run with identical provenance",
            )
            p.add_argument(
                "--ask-continues",
                action="store_true",
                help="Experimental: continue after a missing-info question; block repeated asks for the same tool_name",
            )
            p.add_argument(
                "--recheck-empty-done",
                action="store_true",
                help="Experimental: one reminder on turn0 completion without actual calls",
            )
            p.add_argument(
                "--block-repeated-calls",
                action="store_true",
                help="Experimental native identical-call guard",
            )
            p.add_argument(
                "--soft-stop-seconds",
                type=float,
                default=0.0,
                help="Experimental native remaining-time threshold; zero disables",
            )
            p.add_argument("--timeout", type=float, default=30)
            p.add_argument("--max-steps", type=int, default=10)
            p.add_argument("--max-tokens", type=int, default=256)
            p.add_argument(
                "--compact-tool-spec",
                action="store_true",
                help="Experimental native schema annotation removal; constraints unchanged",
            )
            p.add_argument(
                "--normalize-arguments",
                action="store_true",
                help="Experimental native schema-directed number/bool and enum normalization",
            )
            p.add_argument(
                "--ask-policy-fix",
                action="store_true",
                help="Experimental native prompt: ask last, only for required arguments unresolved by input/history/read results",
            )
            p.add_argument("--context-limit", type=int, default=16384)
            p.add_argument(
                "--fewshot-bank",
                help="Verified original-train native demonstration bank",
            )
            p.add_argument("--fewshot-token-budget", type=int, default=2048)
            p.add_argument(
                "--tool-filter", choices=["knn", "clf", "union"], default=None
            )
            p.add_argument(
                "--tool-filter-bank",
                help="Train-only tool predictor with frozen heldout selection; off by default",
            )
            p.add_argument("--min-generation-seconds", type=float, default=0.0)
            p.add_argument("--soft-deadline-seconds", type=float, default=0.0)
            p.add_argument("--asr-aware-prompt", action="store_true")
            p.add_argument(
                "--current-read-prompt",
                action="store_true",
                help="Experimental native prompt: use current read evidence when needed",
            )
            p.add_argument("--batch-grounded-reads", action="store_true")
            p.add_argument("--recover-empty-search", action="store_true")
            p.add_argument("--date-table", action="store_true")
            p.add_argument("--untranslated-fallback", action="store_true")
            p.add_argument(
                "--max-recovery-calls", type=int, choices=(1, 2, 3), default=3
            )
        else:
            p.add_argument("--predictions", required=True)
            p.add_argument("--traces")
    args = parser.parse_args()
    if args.command == "infer":
        if (
            not math.isfinite(args.soft_deadline_seconds)
            or not 0 <= args.soft_deadline_seconds < args.timeout
        ):
            parser.error("--soft-deadline-seconds must be zero or below --timeout")
        if (
            args.recover_empty_search or args.date_table or args.untranslated_fallback
        ) and args.controller != "native":
            parser.error("Grounding controller flags support native only")
        if args.asr_aware_prompt and args.controller != "native":
            parser.error("--asr-aware-prompt supports --controller native only")
        if args.current_read_prompt and args.controller != "native":
            parser.error("--current-read-prompt supports --controller native only")
        if args.batch_grounded_reads and args.controller != "native":
            parser.error("--batch-grounded-reads supports --controller native only")
        if (
            not math.isfinite(args.min_generation_seconds)
            or args.min_generation_seconds < 0
        ):
            parser.error("--min-generation-seconds must be finite and nonnegative")
        if args.fewshot_bank and args.controller != "native":
            parser.error("--fewshot-bank supports native only")
        if args.fewshot_token_budget <= 0:
            parser.error("--fewshot-token-budget must be positive")
        if not math.isfinite(args.soft_stop_seconds) or args.soft_stop_seconds < 0:
            parser.error("--soft-stop-seconds must be finite and nonnegative")
        if (
            args.block_repeated_calls
            or args.soft_stop_seconds
            or args.min_generation_seconds
            or args.soft_deadline_seconds
        ) and args.controller != "native":
            parser.error("Latency controls support --controller native only")
    if args.command == "infer" and args.ask_policy_fix and args.controller != "native":
        parser.error("--ask-policy-fix supports native only")
    if (
        args.command == "infer"
        and args.repair_env_arguments
        and args.controller != "native"
    ):
        parser.error("--repair-env-arguments supports native only")
    if (
        args.command == "infer"
        and args.normalize_arguments
        and args.controller != "native"
    ):
        parser.error("--normalize-arguments supports native only")
    if (
        args.command == "infer"
        and args.compact_tool_spec
        and args.controller != "native"
    ):
        parser.error("--compact-tool-spec supports native only")
    if (
        args.command == "infer"
        and args.ask_continues
        and args.controller not in {"baseline", "native"}
    ):
        parser.error("--ask-continues supports baseline and native controllers only")
    if (
        args.command == "infer"
        and args.recheck_empty_done
        and args.controller not in {"baseline", "native"}
    ):
        parser.error(
            "--recheck-empty-done supports baseline and native controllers only"
        )
    if (
        getattr(args, "partition", None) in {"dev-A", "dev-B"}
        and args.limit is not None
    ):
        parser.error(
            "Use an explicit subset manifest for dev-A/dev-B; --limit is not allowed"
        )
    if getattr(args, "partition", None) in {"dev-A", "dev-B"} and not args.manifest:
        parser.error("dev-A/dev-B require an explicit manifest")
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
    if args.asr_context_from_env and not args.asr_model:
        parser.error("--asr-context-from-env requires live --asr-model.")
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
    run_inference(args, rows, root, split_name, catalog, budget, transcripts, asr_path)


def run_inference(args, rows, root, split_name, catalog, budget, transcripts, asr_path):
    from .run_io import RunStore, timestamp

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
        commit, dirty = None, None
    source_hashes = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(Path(__file__).parent.glob("*.py"))
    }

    def digest(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest() if path else None

    config = {k: v for k, v in vars(args).items() if k != "resume"}
    # Keep local machine paths out of portable run provenance. Loading still
    # uses the original resolved arguments, and resume compares these paths.
    for key in (
        "root",
        "model",
        "asr_model",
        "manifest",
        "output",
        "transcripts",
        "fewshot_bank",
        "repair_env_arguments",
        "tool_filter_bank",
    ):
        if config.get(key):
            config[key] = os.path.relpath(Path(config[key]).expanduser())
    tool_filter = None
    filter_mode = getattr(args, "tool_filter", None)
    filter_bank = getattr(args, "tool_filter_bank", None)
    if bool(filter_mode) != bool(filter_bank):
        raise ValueError(
            "--tool-filter and --tool-filter-bank must be supplied together"
        )
    if filter_mode:
        from .tool_filter import ToolSetPredictor

        if args.controller != "native":
            raise ValueError("--tool-filter supports native only")
        tool_filter = ToolSetPredictor.load(filter_bank, catalog)
        if tool_filter.config["per_method"].get(filter_mode) is None:
            raise ValueError("Requested tool filter did not pass heldout recall gate")
        config["tool_filter_provenance"] = digest(Path(filter_bank) / "frozen.json")
    fewshot_bank = None
    argument_repair_rules = None
    if getattr(args, "repair_env_arguments", None):
        repair_path = Path(args.repair_env_arguments)
        argument_repair_rules = json.loads(repair_path.read_text())
        config["argument_repair_rules_sha256"] = digest(repair_path)
    if getattr(args, "fewshot_bank", None):
        from .fewshot import FewShotBank

        fewshot_bank = FewShotBank(args.fewshot_bank)
        config["fewshot_provenance"] = fewshot_bank.pin
    identifiers = [r["id"] for r in rows]
    metadata = {
        "mode": "live-audio"
        if asr_path
        else "gold-transcript-train-diagnostic"
        if transcripts is None
        else "local-asr-transcripts",
        "config": config,
        "commit": commit,
        "working_tree_dirty": dirty,
        "source_sha256": source_hashes,
        "models": budget,
        "samples": len(rows),
        "dataset_sha256": digest(root / split_name / f"{split_name}.jsonl"),
        "selection_sha256": hashlib.sha256("\n".join(identifiers).encode()).hexdigest(),
        "manifest_sha256": digest(args.manifest),
        "transcripts_sha256": digest(args.transcripts),
        "deadline_note": "live-audio includes user-history ASR; model load separate; cooperative deadline",
        "resume_note": "train development only; unpaired partial attempts backed up before retry",
    }
    with RunStore(args.output, metadata, identifiers, resume=args.resume) as store:
        completed = set(store.completed)
        pending = [r for r in rows if r["id"] not in completed]
        if not pending:
            store.update_metadata({"status": "complete"})
            print(f"Already complete: {len(completed)}/{len(rows)}", flush=True)
            return
        from .backends import load_backend
        from .pipeline import run_sample

        loaded = time.monotonic()
        backend = load_backend(
            args.backend,
            args.model,
            args.context_limit,
            use_prefix_cache=not getattr(args, "no_prefix_cache", False),
        )
        load_seconds = time.monotonic() - loaded
        asr, asr_load_seconds = None, 0.0
        if asr_path:
            from .asr import load_asr

            loaded = time.monotonic()
            asr = load_asr(args.asr_backend, asr_path, args.asr_language)
            asr_load_seconds = time.monotonic() - loaded
        runtime = load_runtime(root, split_name)
        loads = store.meta.get("load_events", [])
        loads.append(
            {
                "at": timestamp(),
                "model_load_seconds": round(load_seconds, 3),
                "asr_load_seconds": round(asr_load_seconds, 3),
            }
        )
        store.update_metadata(
            {
                "status": "running",
                "load_events": loads,
                "model_load_seconds": store.meta.get(
                    "model_load_seconds", round(load_seconds, 3)
                ),
                "asr_load_seconds": store.meta.get(
                    "asr_load_seconds", round(asr_load_seconds, 3)
                ),
            }
        )
        for row in pending:
            env = runtime.ToolEnv(split_name, row["id"], root=root)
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
                asr_context_from_env=getattr(args, "asr_context_from_env", False),
                transcripts=transcripts,
                tool_filter=tool_filter,
                tool_filter_mode=filter_mode,
                controller=args.controller,
                ask_continues=getattr(args, "ask_continues", False),
                recheck_empty_done=getattr(args, "recheck_empty_done", False),
                recover_empty_search=getattr(args, "recover_empty_search", False),
                date_table=getattr(args, "date_table", False),
                untranslated_fallback=getattr(args, "untranslated_fallback", False),
                max_recovery_calls=getattr(args, "max_recovery_calls", 3),
                compact_tool_spec=getattr(args, "compact_tool_spec", False),
                normalize_arguments=getattr(args, "normalize_arguments", False),
                argument_repair_rules=argument_repair_rules,
                ask_policy_fix=getattr(args, "ask_policy_fix", False),
                block_repeated_calls=getattr(args, "block_repeated_calls", False),
                soft_stop_seconds=getattr(args, "soft_stop_seconds", 0.0),
                min_generation_seconds=getattr(args, "min_generation_seconds", 0.0),
                soft_deadline_seconds=getattr(args, "soft_deadline_seconds", 0.0),
                asr_aware_prompt=getattr(args, "asr_aware_prompt", False),
                current_read_prompt=getattr(args, "current_read_prompt", False),
                batch_grounded_reads=getattr(args, "batch_grounded_reads", False),
                fewshot_bank=fewshot_bank,
                fewshot_token_budget=getattr(args, "fewshot_token_budget", 2048),
            )
            store.append({"id": row["id"], **pred}, {"id": row["id"], **trace}, mapping)
            print(
                f"{len(store.completed)}/{len(rows)} {row['id']}: "
                f"{len(pred['tool_calls'])} calls, {trace['stop_reason']}, "
                f"{trace['elapsed_seconds']:.2f}s",
                flush=True,
            )
        store.update_metadata({"status": "complete", "completed_at": timestamp()})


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
