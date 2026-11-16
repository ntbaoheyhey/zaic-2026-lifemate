"""CPU-only trace accounting; missing timings remain unknown, details stay local."""

import argparse
import hashlib
import json
import math
import statistics
from collections import Counter
from pathlib import Path

from diagnose_runs import percentile

from lifemate.data import make_input, read_jsonl, select_rows
from lifemate.run_io import atomic_json


def distribution(values):
    present = [v for v in values if v is not None]
    return {
        "observed": len(present),
        "missing": len(values) - len(present),
        "sum": sum(present) if present else None,
        "p50": percentile(present, 0.5),
        "p95": percentile(present, 0.95),
        "max": max(present) if present else None,
    }


def pearson(pairs):
    pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
    if len(pairs) < 2:
        return None
    x, y = zip(*pairs, strict=True)
    a, b = statistics.mean(x), statistics.mean(y)
    denominator = math.sqrt(sum((v - a) ** 2 for v in x) * sum((v - b) ** 2 for v in y))
    return (
        sum((v - a) * (w - b) for v, w in pairs) / denominator if denominator else None
    )


def sample_details(trace, item, prediction):
    # Native emits one event per proposal. Count generation only once per step.
    turns = {}
    for event in trace.get("trace", []):
        if "step" not in event:
            continue
        step = event["step"]
        metrics = {
            k: event.get(k)
            for k in (
                "prompt_tokens",
                "cached_prompt_tokens",
                "generated_tokens",
                "prefill_seconds",
                "generate_seconds",
                "finish_reason",
            )
        }
        if step in turns and turns[step] != metrics:
            raise ValueError("Inconsistent generation telemetry within one step")
        turns[step] = metrics
    terminal = trace.get("terminal_generation", {})
    last = turns[max(turns)] if turns else {}
    # A timed-out backend completion has no normal trace event. A distinct final
    # metric record can be added; if identical, its origin is ambiguous.
    distinct = bool(terminal) and any(terminal.get(k) != last.get(k) for k in terminal)
    terminal_added = bool(trace.get("timed_out") and distinct)
    measured = list(turns.values()) + ([terminal] if terminal_added else [])
    prefill = sum(t.get("prefill_seconds") or 0 for t in measured)
    decode = sum(t.get("generate_seconds") or 0 for t in measured)
    asr = trace.get("asr_seconds")
    calls = prediction["tool_calls"]
    signatures = [json.dumps(c, sort_keys=True, ensure_ascii=False) for c in calls]
    tools = {
        name
        for app in item["context"]["installed_apps"].values()
        for name in app["tools"]
    }
    tools.add("sys.ask_missing_info")
    return {
        "id": trace["id"],
        "timed_out": bool(trace.get("timed_out")),
        "elapsed_seconds": trace["elapsed_seconds"],
        "asr_seconds": asr,
        "prefill_observed_seconds": prefill,
        "decode_observed_seconds": decode,
        "tool_seconds": None,
        "overhead_seconds": None,
        "unattributed_seconds": trace["elapsed_seconds"]
        - (asr or 0)
        - prefill
        - decode,
        "recorded_turns": len(turns),
        "terminal_added": terminal_added,
        "model_turns_lower_bound": len(turns) + int(terminal_added),
        "timeout_turn_inferred": max(turns, default=-1) + 2 if terminal_added else None,
        "timeout_prompt_tokens": None,
        "last_recorded_prompt_tokens": last.get("prompt_tokens"),
        "calls_executed": len(calls),
        "exact_repeated_calls": len(calls) - len(set(signatures)),
        "length_turns": sum(t.get("finish_reason") == "length" for t in measured),
        "cache_hit_turns": sum(
            (t.get("cached_prompt_tokens") or 0) > 0 for t in turns.values()
        ),
        "tool_count": len(tools),
        "history_turns": len(item["history"]),
        "history_characters": len(json.dumps(item["history"], ensure_ascii=False)),
        "ask_continued": any(e.get("ask_continued") for e in trace.get("trace", [])),
        "empty_done_rechecked": any(
            e.get("empty_done_rechecked") for e in trace.get("trace", [])
        ),
        "turns": [{"step": step, **value} for step, value in sorted(turns.items())],
        "terminal_generation": terminal,
    }


def summarize(details):
    turns = [t for d in details for t in d["turns"]]
    total = sum(d["elapsed_seconds"] for d in details)
    timed_out = [d for d in details if d["timed_out"]]
    fields = (
        "elapsed_seconds",
        "asr_seconds",
        "prefill_observed_seconds",
        "decode_observed_seconds",
        "unattributed_seconds",
        "tool_seconds",
        "overhead_seconds",
        "model_turns_lower_bound",
        "tool_count",
        "history_turns",
    )
    return {
        "samples": len(details),
        "timeouts": len(timed_out),
        "sample_distributions": {
            k: distribution([d[k] for d in details]) for k in fields
        },
        "turn_distributions": {
            k: distribution([t.get(k) for t in turns])
            for k in (
                "prompt_tokens",
                "generated_tokens",
                "cached_prompt_tokens",
                "prefill_seconds",
                "generate_seconds",
            )
        },
        "observed_prefill_fraction_of_elapsed": sum(
            d["prefill_observed_seconds"] for d in details
        )
        / total
        if total
        else None,
        "recorded_turns": len(turns),
        "length_turns": sum(d["length_turns"] for d in details),
        "length_fraction_recorded_turns": sum(d["length_turns"] for d in details)
        / len(turns)
        if turns
        else None,
        "cache_hit_fraction_recorded_turns": sum(d["cache_hit_turns"] for d in details)
        / len(turns)
        if turns
        else None,
        "ask_continued_samples": sum(d["ask_continued"] for d in details),
        "empty_done_rechecked_samples": sum(d["empty_done_rechecked"] for d in details),
        "timeout_breakdown": {
            "recorded_turn_counts": dict(
                Counter(d["recorded_turns"] for d in timed_out)
            ),
            "inferred_timeout_turn_counts": dict(
                Counter(str(d["timeout_turn_inferred"]) for d in timed_out)
            ),
            "calls_executed": distribution([d["calls_executed"] for d in timed_out]),
            "samples_with_exact_repeated_calls": sum(
                d["exact_repeated_calls"] > 0 for d in timed_out
            ),
            "samples_with_length": sum(d["length_turns"] > 0 for d in timed_out),
            "last_recorded_prompt_tokens": distribution(
                [d["last_recorded_prompt_tokens"] for d in timed_out]
            ),
        },
        "elapsed_pearson": {
            k: pearson([(d[k], d["elapsed_seconds"]) for d in details])
            for k in ("tool_count", "history_turns", "history_characters")
        },
        "limitations": [
            "Tool execution and overhead were not timed separately; unattributed includes both and missing generation time.",
            "Timeout attempt prompt tokens/step were not recorded; inferred turns are estimates and last prompt is from the preceding completed turn.",
            "MLX prefill/decode telemetry is stream-estimated; negative residuals are kept visible, not clamped.",
            "Correlations are descriptive, not causal; no labels or hidden state are accessed for analysis.",
        ],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True)
    p.add_argument("--manifest", default="outputs/dev-ab.json")
    p.add_argument("--predictions", nargs="+", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--details", required=True)
    args = p.parse_args()
    if Path(args.output).exists() or Path(args.details).exists():
        raise ValueError("Choose unused output paths")
    if not Path(args.details).resolve().is_relative_to(Path("outputs").resolve()):
        raise ValueError("Per-sample details must stay under gitignored outputs")
    items = {
        r["id"]: make_input(r, "train")
        for r in select_rows(args.root, "train", args.manifest, "dev-A")
    }
    result, local = {}, {}
    for name in args.predictions:
        path = Path(name)
        meta = json.loads(path.with_suffix(".run.json").read_text())
        if meta["status"] != "complete" or meta["config"]["partition"] != "dev-A":
            raise ValueError("Only completed dev-A runs are eligible")
        preds = {r["id"]: r for r in read_jsonl(path)}
        trace_path = path.with_suffix(".traces.jsonl")
        traces = read_jsonl(trace_path)
        if set(preds) != set(items) or {r["id"] for r in traces} != set(items):
            raise ValueError("Run IDs must exactly match dev-A manifest")
        details = [sample_details(t, items[t["id"]], preds[t["id"]]) for t in traces]
        result[name] = {
            **summarize(details),
            "source_sha256": hashlib.sha256(trace_path.read_bytes()).hexdigest(),
            "run_provenance": str(path.with_suffix(".run.json")),
        }
        local[name] = details
    atomic_json(args.details, local)
    atomic_json(args.output, result)
    for name, r in result.items():
        print(
            json.dumps(
                {
                    "run": name,
                    "samples": r["samples"],
                    "timeouts": r["timeouts"],
                    "prefill_fraction": r["observed_prefill_fraction_of_elapsed"],
                    "length_fraction": r["length_fraction_recorded_turns"],
                    "ask_continued_samples": r["ask_continued_samples"],
                }
            )
        )


if __name__ == "__main__":
    main()
