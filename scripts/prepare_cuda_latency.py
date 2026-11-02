"""Build a local dev-A-only latency bundle; never uploads data or starts a model."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
from pathlib import Path

from transcribe_training import digest

from lifemate.data import load_runtime, make_input, read_jsonl
from lifemate.run_io import atomic_json

OPTION_FLAGS = (
    "ask_continues",
    "recheck_empty_done",
    "compact_tool_spec",
    "normalize_arguments",
    "ask_policy_fix",
    "block_repeated_calls",
)


def best_options(state, source_run, reference):
    best, cfg = state["best"], source_run["config"]
    options = {key: cfg.get(key, False) for key in OPTION_FLAGS}
    options["soft_stop_seconds"] = float(cfg.get("soft_stop_seconds", 0))
    declared = {key: False for key in OPTION_FLAGS}
    declared["soft_stop_seconds"] = 0.0
    tokens = iter(best["flags"])
    seen = set()
    for token in tokens:
        key = token.removeprefix("--").replace("-", "_")
        if key in seen or key not in declared:
            raise ValueError("Unknown or repeated best configuration flag")
        seen.add(key)
        if key == "soft_stop_seconds":
            try:
                declared[key] = float(next(tokens))
            except (StopIteration, ValueError) as exc:
                raise ValueError("Best soft-stop flag needs a numeric value") from exc
        else:
            declared[key] = True
    for flags in (options, declared):
        if (
            not math.isfinite(flags["soft_stop_seconds"])
            or flags["soft_stop_seconds"] < 0
        ):
            raise ValueError("Soft-stop threshold must be finite and nonnegative")
    if (
        best["controller"] != cfg["controller"]
        or declared != options
        or Path(best["gold_output"]).resolve() != Path(reference).resolve()
        or Path(best["model"]).resolve() != Path(cfg["model"]).resolve()
    ):
        raise ValueError("Reference does not match current best configuration")
    if cfg["timeout"] != 30:
        raise ValueError("Submission watchdog requires the fixed 30-second budget")
    return {
        **options,
        **{
            key: cfg[key]
            for key in (
                "controller",
                "timeout",
                "max_steps",
                "max_tokens",
                "context_limit",
            )
        },
    }


def sanitize(row):
    item = make_input(row, "train")
    history, user_turn = [], 0
    original_users = [t for t in row.get("history", []) if t.get("role") == "user"]
    for turn in item["history"]:
        if turn["role"] == "user":
            history.append(
                {
                    "role": "user",
                    "audio": original_users[user_turn]["audio"],
                    "audio_text": turn["text"],
                }
            )
            user_turn += 1
        else:
            history.append(turn)
    return {
        "id": row["id"],
        "audio": row["audio"],
        "audio_text": item["request"],
        "context": item["context"],
        "history": history,
    }


def validate_selection(original, dev_ab, source_run, predictions):
    ids = dev_ab["partitions"]["dev-A"]
    if len(ids) != 152 or len(set(ids)) != 152:
        raise ValueError("CUDA latency requires the complete 152-ID dev-A selection")
    if not set(ids) <= set(original["partitions"]["dev"]):
        raise ValueError("Latency selection is outside original dev")
    if set(ids) & set(dev_ab["partitions"].get("dev-B", [])):
        raise ValueError("dev-A/dev-B overlap")
    if set(ids) & set(original["partitions"].get("validation", [])):
        raise ValueError("Validation is excluded from the latency bundle")
    if original["dataset_sha256"] != dev_ab["dataset_sha256"]:
        raise ValueError("Manifest dataset provenance mismatch")
    selection_hash = hashlib.sha256("\n".join(ids).encode()).hexdigest()
    if (
        source_run.get("status") != "complete"
        or source_run.get("mode") != "gold-transcript-train-diagnostic"
        or source_run.get("dataset_sha256") != original["dataset_sha256"]
        or source_run.get("selection_sha256") != selection_hash
        or [r["id"] for r in predictions] != ids
    ):
        raise ValueError("MLX reference is not a complete matching dev-A gold run")
    cfg = source_run["config"]
    if cfg["backend"] != "mlx" or cfg["controller"] not in {"baseline", "native"}:
        raise ValueError("Unsupported reference backend/controller")
    return ids


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--reference", required=True, type=Path)
    p.add_argument("--original-manifest", default="outputs/splits.json", type=Path)
    p.add_argument("--dev-ab", default="outputs/dev-ab.json", type=Path)
    p.add_argument("--state", default="outputs/autopilot-state.json", type=Path)
    p.add_argument(
        "--model-key", choices=["qwen3.5-4b", "qwen3-4b"], default="qwen3.5-4b"
    )
    p.add_argument("--output-dir", required=True, type=Path)
    args = p.parse_args()
    if args.output_dir.exists() or not args.output_dir.resolve().is_relative_to(
        Path("outputs").resolve()
    ):
        p.error("Use a fresh directory inside local gitignored outputs/")
    original = json.loads(args.original_manifest.read_text())
    dev_ab = json.loads(args.dev_ab.read_text())
    ref_meta_path = args.reference.with_suffix(".run.json")
    source_run = json.loads(ref_meta_path.read_text())
    predictions = read_jsonl(args.reference)
    ids = validate_selection(original, dev_ab, source_run, predictions)
    state = json.loads(args.state.read_text())
    options = best_options(state, source_run, args.reference)
    if digest(args.root / "train/train.jsonl") != original["dataset_sha256"]:
        raise ValueError("Original dataset hash mismatch")
    if source_run.get("manifest_sha256") != digest(args.dev_ab):
        raise ValueError("Reference manifest hash mismatch")
    allowed = json.loads(Path("configs/models.json").read_text())[args.model_key]
    if any(
        source_run["models"]["llm"].get(key) != allowed[key]
        for key in ("repo_id", "revision")
    ):
        raise ValueError("Reference uses a different allowlisted model")
    actual_source = {
        path.name: digest(path) for path in Path("src/lifemate").glob("*.py")
    }
    # Source changes may be harmless, but cannot silently claim parity. Explicitly
    # list them so the runner and analyst retain this provenance difference.
    source_changes = sorted(
        name
        for name in actual_source
        if source_run["source_sha256"].get(name) != actual_source[name]
    )
    rows = {r["id"]: r for r in read_jsonl(args.root / "train/train.jsonl")}
    args.output_dir.mkdir(parents=True, exist_ok=False)
    data = args.output_dir / "data/train"
    data.mkdir(parents=True)
    payload = "".join(
        json.dumps(sanitize(rows[sid]), ensure_ascii=False) + "\n" for sid in ids
    )
    (data / "train.jsonl").write_text(payload)
    atomic_json(
        args.output_dir / "dev-a.json",
        {"dataset_sha256": digest(data / "train.jsonl"), "partitions": {"dev-A": ids}},
    )
    shutil.copy2(
        args.root / "train/train_tools_catalog.json", data / "train_tools_catalog.json"
    )
    # These files are runtime resources, copied verbatim, never parsed into agent
    # input. Only the supplied ToolEnv opens them during an actual sample run.
    for sid in ids:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
            raise ValueError("Unsafe sample ID path")
        target = data / "train_environment" / sid
        target.mkdir(parents=True)
        shutil.copy2(
            args.root / "train/train_environment" / sid / "state.json",
            target / "state.json",
        )
    shutil.copytree(
        args.root / "train/zaic_tools",
        data / "zaic_tools",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copytree(
        "src/lifemate",
        args.output_dir / "src/lifemate",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copy2("pyproject.toml", args.output_dir / "pyproject.toml")
    (args.output_dir / "scripts").mkdir()
    for name in ("cuda_latency.py", "submission_runtime.py"):
        shutil.copy2(Path("scripts") / name, args.output_dir / "scripts" / name)
    (args.output_dir / "docs").mkdir()
    shutil.copy2("docs/kaggle-latency.md", args.output_dir / "docs/kaggle-latency.md")
    (args.output_dir / "notebooks").mkdir()
    shutil.copy2(
        "notebooks/kaggle-latency.ipynb",
        args.output_dir / "notebooks/kaggle-latency.ipynb",
    )
    shutil.copy2("configs/models.json", args.output_dir / "models-allowlist.json")
    atomic_json(args.output_dir / "mlx-parity10.json", predictions[:10])
    runtime = load_runtime(args.root, "train")
    initial_hashes = {}
    for sid in ids:
        env = runtime.ToolEnv("train", sid, root=args.root)
        initial_hashes[sid] = env.get_state_hash()
        if env.get_tool_calls():
            raise ValueError("Initial hash audit must not execute tool calls")
    bundle = {
        "kind": "Private local dev-A gold latency/parity bundle; no upload or model execution",
        "samples": len(ids),
        "parity_samples": 10,
        "initial_state_hashes": initial_hashes,
        "config": options,
        "best": {
            key: state["best"].get(key)
            for key in ("id", "controller", "flags", "g1_passed", "g1_risk")
        },
        "watchdog": {"seconds": 30, "kind": "spawn-process-sigkill"},
        "model": {
            "repo_id": allowed["base_model"],
            "revision": allowed["base_revision"],
            "base_parameter_count": allowed["base_parameter_count"],
            "license": allowed["license"],
        },
        "reference": {
            "predictions_sha256": digest(args.reference),
            "run_sha256": digest(ref_meta_path),
            "original_manifest_sha256": digest(args.original_manifest),
            "dev_ab_sha256": digest(args.dev_ab),
            "source_changes_since_mlx_run": source_changes,
        },
        "files_sha256": {
            str(path.relative_to(args.output_dir)): digest(path)
            for path in sorted(args.output_dir.rglob("*"))
            if path.is_file()
        },
        "restrictions": "No dev-B, validation, labels, final states, audio or credentials. Runtime-only initial states are accessible to ToolEnv. Keep dataset, notebook and output private. Remote execution uses only user-authorized accounts and available free quota.",
    }
    atomic_json(args.output_dir / "bundle.json", bundle)
    from cuda_latency import verify_bundle

    verify_bundle(args.output_dir)
    print(
        json.dumps(
            {
                "output": str(args.output_dir),
                "samples": len(ids),
                "source_changes": source_changes,
                "executed": False,
            }
        )
    )


if __name__ == "__main__":
    main()
