"""Compare frozen-source P50, production P30 and notebook prediction receipts."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from lifemate.run_io import atomic_json

PREDICTION_FIELDS = {"id", "tool_calls", "state_hash"}
OUTPUT_FIELDS = PREDICTION_FIELDS | {"time"}


def read_rows(path, *, timed):
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
    ids = set()
    for row in rows:
        if (not isinstance(row, dict) or not PREDICTION_FIELDS <= set(row)
                or not isinstance(row["id"], str) or row["id"] in ids
                or not isinstance(row["tool_calls"], list)
                or not isinstance(row["state_hash"], str) or not row["state_hash"]):
            raise ValueError("Invalid or duplicate prediction row")
        if timed and (set(row) != OUTPUT_FIELDS or type(row["time"]) is not int or row["time"] < 0):
            raise ValueError("Release rows require exactly four fields and measured integer milliseconds")
        ids.add(row["id"])
    return rows


def aligned(left, right, expected):
    if len(left) != expected or len(right) != expected:
        raise ValueError("Prediction count differs from the required complete panel")
    if [r["id"] for r in left] != [r["id"] for r in right]:
        raise ValueError("Prediction IDs or order differ")


def same_prediction(left, right):
    return all(left[k] == right[k] for k in PREDICTION_FIELDS)


def p50_comparison(reference, p50, *, expected=634):
    aligned(reference, p50, expected)
    differences = [{"index": i, "id": a["id"],
                    "tool_calls_equal": a["tool_calls"] == b["tool_calls"],
                    "state_hash_equal": a["state_hash"] == b["state_hash"]}
                   for i, (a, b) in enumerate(zip(reference, p50, strict=True))
                   if not same_prediction(a, b)]
    return {"samples": expected, "identical": expected - len(differences),
            "differences": differences, "all_identical": not differences,
            "acceptance": "Every difference needs investigation; no nondeterminism exception inferred"}


def timing(rows):
    values = sorted(r["time"] / 1000 for r in rows)
    if not values:
        raise ValueError("Cannot summarize an empty timing panel")
    middle = len(values) // 2
    return {"samples": len(values),
            "p50_seconds": (values[middle - 1] + values[middle]) / 2 if len(values) % 2 == 0 else values[middle],
            "p95_seconds": values[math.ceil(len(values) * .95) - 1],
            "max_seconds": values[-1], "over_27": sum(v > 27 for v in values),
            "over_30": sum(v > 30 for v in values)}


def production_evidence(p30, traces):
    """Audit measured time and the actual parent-owned environment receipts."""
    if traces is None:
        return [{"reason": "missing_production_traces"}]
    aligned(p30, traces, len(p30))
    issues = []
    for index, (row, trace) in enumerate(zip(p30, traces, strict=True)):
        elapsed = trace.get("elapsed_seconds")
        valid_time = (type(elapsed) in (int, float)
                      and math.isfinite(elapsed) and elapsed >= 0)
        reasons = []
        if not valid_time or int(elapsed * 1000) != row["time"]:
            reasons.append("time_not_derived_from_measured_elapsed")
        if not valid_time or elapsed > 30:
            reasons.append("hard_deadline_exceeded_or_unknown")
        if trace.get("watchdog_seconds") != 30:
            reasons.append("production_watchdog_not_30_seconds")
        if trace.get("execution_error") is not False:
            reasons.append("execution_error_or_unknown")
        for flag in ("state_hash_known", "actual_calls_complete", "tool_completion_known"):
            if trace.get(flag) is not True:
                reasons.append(flag + "_not_confirmed")
        if reasons:
            issues.append({"index": index, "id": row["id"], "reasons": reasons})
    return issues


def p30_comparison(p50, p30, *, expected=634, traces=None):
    aligned(p50, p30, expected)
    evidence_issues = production_evidence(p30, traces)
    prefixes, unexpected, identical = [], [], 0
    for index, (full, production) in enumerate(zip(p50, p30, strict=True)):
        if same_prediction(full, production):
            identical += 1
            continue
        calls = production["tool_calls"]
        prefix = (len(calls) < len(full["tool_calls"])
                  and calls == full["tool_calls"][:len(calls)])
        trace = traces[index] if traces is not None else {}
        reason = trace.get("stop_reason")
        deadline_confirmed = (
            (reason == "soft_deadline" and trace.get("soft_deadline_reached") is True)
            or (reason == "hard_timeout" and trace.get("watchdog_fired") is True)
            or (reason == "timeout" and trace.get("timed_out") is True)
            or (reason == "generation_budget_stop"
                and any(event.get("not_executed") == "insufficient generation time"
                        for event in trace.get("trace", []) if isinstance(event, dict)))
        )
        entry = {"index": index, "id": full["id"], "p50_seconds": full["time"] / 1000,
                 "p30_seconds": production["time"] / 1000,
                 "p50_calls": len(full["tool_calls"]), "p30_calls": len(calls),
                 "strict_call_prefix": prefix, "stop_reason": reason,
                 "deadline_confirmed": deadline_confirmed}
        if prefix and full["time"] > 27000 and deadline_confirmed:
            prefixes.append(entry)
        else:
            unexpected.append(entry)
    return {"samples": expected, "identical": identical, "deadline_prefixes": prefixes,
            "unexpected": unexpected, "only_permitted_call_differences": not unexpected,
            "production_evidence_issues": evidence_issues,
            "production_evidence_pass": not unexpected and not evidence_issues,
            "prefix_state_validation": "Required independently through the supplied ToolEnv/kit validator",
            "production_timing": timing(p30)}


def notebook_comparison(cli, notebook, *, expected):
    aligned(cli, notebook, expected)
    exact = sum(same_prediction(a, b) for a, b in zip(cli, notebook, strict=True))
    time_equal = sum(a["time"] == b["time"] for a, b in zip(cli, notebook, strict=True))
    return {"samples": expected, "predictions_identical": exact,
            "all_predictions_identical": exact == expected,
            "independently_measured_time_fields_equal": time_equal,
            "all_fields_equal": all(a == b for a, b in zip(cli, notebook, strict=True)),
            "timing_note": "Both paths retain their own measured milliseconds; times are never copied or fabricated"}


def notebook_shard(cli, notebook, panel):
    """Require one complete public half, not an arbitrary matching partial run."""
    if len(panel) != 634:
        raise ValueError("Notebook qualification requires the complete public panel")
    report = notebook_comparison(cli, notebook, expected=317)
    ids = [row["id"] for row in cli]
    for index, start in enumerate((0, 317)):
        if ids == [row["id"] for row in panel[start:start + 317]]:
            return {**report, "shard_index": index, "full_shard_verified": True}
    raise ValueError("Notebook inputs differ from either complete ordered public shard")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("reference", "p50", "p30", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--p30-traces", type=Path, required=True)
    parser.add_argument("--notebook", type=Path)
    parser.add_argument("--notebook-cli", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Never overwrite a parity receipt")
    reference = read_rows(args.reference, timed=False)
    p50 = read_rows(args.p50, timed=True)
    p30 = read_rows(args.p30, timed=True)
    traces = [json.loads(line) for line in args.p30_traces.read_text().splitlines()]
    paths = {"reference": args.reference, "p50": args.p50, "p30": args.p30,
             "p30_traces": args.p30_traces}
    report = {"source_commit": args.source_commit, "p50": p50_comparison(reference, p50),
              "p50_t4_timing": timing(p50), "p30": p30_comparison(p50, p30, traces=traces),
              "rtx5090_timing_measured": False, "sealed": False}
    if bool(args.notebook) != bool(args.notebook_cli):
        raise ValueError("Supply both notebook and matching CLI shard paths")
    if args.notebook:
        cli = read_rows(args.notebook_cli, timed=True)
        notebook = read_rows(args.notebook, timed=True)
        report["notebook"] = notebook_shard(cli, notebook, p50)
        paths.update(notebook=args.notebook, notebook_cli=args.notebook_cli)
    report["files_sha256"] = {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in paths.items()}
    atomic_json(args.output, report)
    print(json.dumps({"p50_identical": report["p50"]["identical"],
                      "p30_deadline_prefixes": len(report["p30"]["deadline_prefixes"]),
                      "p30_unexpected": len(report["p30"]["unexpected"])}))


if __name__ == "__main__":
    main()
