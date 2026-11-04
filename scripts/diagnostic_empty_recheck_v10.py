"""Matched initial-empty recheck ablation; reuse only unreachable branch outputs.

Eligibility is based on controller trace, never target labels. Every eligible
control is rerun and its first generation/prediction must match the frozen run.
The unchanged majority is reused because the flag is only read at that branch.
"""

import argparse
import hashlib
import json
from pathlib import Path

from diagnose_v10 import selected

from lifemate.backends import MLXBackend
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate.pipeline import run_sample
from lifemate.run_io import atomic_json


def eligible(trace):
    return any(e.get("step") == 0 and e.get("final_text") for e in trace["trace"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Preserve prior ablations")
    run = json.loads(args.control.with_suffix(".run.json").read_text())
    config = run["config"]
    if (
        config["backend"] != "mlx"
        or config.get("asr_model")
        or config.get("transcripts")
    ):
        raise ValueError("This ablation requires a gold Mac control")
    expected = {
        "controller": "native",
        "timeout": 60,
        "max_steps": 10,
        "max_tokens": 256,
        "block_repeated_calls": True,
        "min_generation_seconds": 3,
        "fewshot_token_budget": 2048,
    }
    disabled = (
        "recheck_empty_done",
        "ask_continues",
        "normalize_arguments",
        "compact_tool_spec",
        "ask_policy_fix",
        "asr_aware_prompt",
        "current_read_prompt",
        "batch_grounded_reads",
        "soft_stop_seconds",
        "soft_deadline_seconds",
        "repair_env_arguments",
        "no_prefix_cache",
    )
    if any(config.get(k) != v for k, v in expected.items()) or any(
        config.get(k) for k in disabled
    ):
        raise ValueError("Control differs from the preregistered main configuration")
    if (
        json.loads(Path("outputs/handoff/mac-model.json").read_text())["session"] != "D"
        or not Path("outputs/handoff/mac-model.lockdir").is_dir()
    ):
        raise ValueError("Shared Mac lock must be owned by D")
    predictions = {r["id"]: r for r in read_jsonl(args.control)}
    traces = {r["id"]: r for r in read_jsonl(args.control.with_suffix(".traces.jsonl"))}
    rows = selected(args.root, "dev-A")
    if set(predictions) != {r["id"] for r in rows} or set(traces) != set(predictions):
        raise ValueError("Complete paired dev-A is required")
    catalog, runtime = (
        tools_from_catalog(args.root, "train"),
        load_runtime(args.root, "train"),
    )
    model = MLXBackend(config["model"])
    bank = FewShotBank(config["fewshot_bank"])
    report = {
        "status": "running",
        "samples": len(rows),
        "control": str(args.control),
        "eligible_ids": [r["id"] for r in rows if eligible(traces[r["id"]])],
        "config": config,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "reused": [],
        "controls_verified": [],
        "caveat": "All152 output rows; model rerun only for the label-blind initial-empty branch. Latency for reused rows is inherited, not remeasured.",
    }
    atomic_json(args.output.with_suffix(".run.json"), report)
    with (
        args.output.open("x") as predfile,
        args.output.with_suffix(".traces.jsonl").open("x") as tracefile,
    ):
        for row in rows:
            ident = row["id"]
            pred, trace = predictions[ident], traces[ident]
            if eligible(trace):
                options = {
                    "controller": "native",
                    "timeout": 60,
                    "max_steps": 10,
                    "max_tokens": 256,
                    "block_repeated_calls": True,
                    "min_generation_seconds": 3,
                    "fewshot_bank": bank,
                    "fewshot_token_budget": 2048,
                }
                env = runtime.ToolEnv("train", ident, root=args.root)
                checked, checked_trace, _ = run_sample(
                    row, "train", args.root, catalog, env, model, **options
                )
                checked["id"] = ident
                original_first = next(
                    e["model_output"]
                    for e in trace["trace"]
                    if e.get("step") == 0 and "model_output" in e
                )
                checked_first = next(
                    e["model_output"]
                    for e in checked_trace["trace"]
                    if e.get("step") == 0 and "model_output" in e
                )
                if checked != pred or original_first != checked_first:
                    report.update(status="control_parity_failed", failed_id=ident)
                    atomic_json(args.output.with_suffix(".run.json"), report)
                    raise ValueError(
                        f"Frozen control changed for {ident}; no valid paired conclusion"
                    )
                report["controls_verified"].append(ident)
                env = runtime.ToolEnv("train", ident, root=args.root)
                pred, trace, _ = run_sample(
                    row,
                    "train",
                    args.root,
                    catalog,
                    env,
                    model,
                    recheck_empty_done=True,
                    **options,
                )
                pred["id"], trace["id"] = ident, ident
                treatment_first = next(
                    e["model_output"]
                    for e in trace["trace"]
                    if e.get("step") == 0 and "model_output" in e
                )
                if treatment_first != original_first:
                    report.update(
                        status="treatment_first_turn_parity_failed", failed_id=ident
                    )
                    atomic_json(args.output.with_suffix(".run.json"), report)
                    raise ValueError("Ablation changed before the intervention branch")
                print(
                    json.dumps(
                        {
                            "id": ident,
                            "calls": len(pred["tool_calls"]),
                            "reason": trace["stop_reason"],
                        }
                    ),
                    flush=True,
                )
            else:
                report["reused"].append(ident)
            predfile.write(json.dumps(pred, ensure_ascii=False) + "\n")
            tracefile.write(json.dumps(trace, ensure_ascii=False) + "\n")
            predfile.flush()
            tracefile.flush()
    report.update(status="complete")
    atomic_json(args.output.with_suffix(".run.json"), report)


if __name__ == "__main__":
    main()
