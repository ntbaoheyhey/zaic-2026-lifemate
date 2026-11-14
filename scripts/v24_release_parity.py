"""Compare frozen-source P50, production P30 and notebook prediction receipts."""

import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

from v24_release_qualification import ids_sha256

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


def run_binding(path, rows, release_sha256, *, seconds, shard):
    record = json.loads(Path(path).read_text())
    expected = {
        "release_sha256": release_sha256, "split": "public_test",
        "cpu_smoke": False, "qualification_only": True,
        "qualification_shard": shard, "samples": 317,
        "selection_sha256": ids_sha256(rows),
        "watchdog_seconds": seconds, "internal_seconds": 0 if seconds == 50 else 27,
        "output_time_unit": "milliseconds",
    }
    if len(rows) != 317 or any(
        type(record.get(key)) is not type(value) or record.get(key) != value
        for key, value in expected.items()
    ):
        raise ValueError("Runtime receipt does not bind this complete GPU shard and frozen release")
    return expected


def notebook_execution(source, executed, expected_sha256):
    if hashlib.sha256(Path(source).read_bytes()).hexdigest() != expected_sha256:
        raise ValueError("Notebook source differs from the frozen release")
    original, result = (json.loads(Path(path).read_text()) for path in (source, executed))
    original_cells = [cell for cell in original["cells"] if cell["cell_type"] == "code"]
    executed_cells = [cell for cell in result["cells"] if cell["cell_type"] == "code"]
    if (len(original_cells) != 4 or len(executed_cells) != 4
            or any("".join(a["source"]) != "".join(b["source"])
                   for a, b in zip(original_cells, executed_cells, strict=True))
            or [cell.get("execution_count") for cell in executed_cells] != [1, 2, 3, 4]
            or any(output.get("output_type") == "error"
                   for cell in executed_cells for output in cell.get("outputs", []))):
        raise ValueError("Require all four unchanged notebook cells executed once without errors")
    return {"source_sha256": expected_sha256, "cells_executed": 4,
            "executed_sha256": hashlib.sha256(Path(executed).read_bytes()).hexdigest(),
            "all_cells_unchanged": True}


def bind_qualification(args, report, p50, p30, cli, notebook):
    """Bind measured output to frozen-source runs, then invoke the supplied kit."""
    release = json.loads(args.qualified_release.read_text())
    release_sha = hashlib.sha256(args.qualified_release.read_bytes()).hexdigest()
    if (release.get("status") != "qualification"
            or release.get("source_commit") != args.source_commit
            or release.get("reference_public_sha256") != report["files_sha256"]["reference"]
            or release.get("qualification_panel", {}).get("ids_sha256") != ids_sha256(p50)):
        raise ValueError("Qualification source, reference or complete public panel changed")
    receipt_paths = {}
    for mode, panel, paths in (("p50", p50, args.p50_runs), ("p30", p30, args.p30_runs)):
        for index, path in enumerate(paths):
            run_binding(path, panel[index * 317:(index + 1) * 317], release_sha,
                        seconds=50 if mode == "p50" else 30, shard=index)
            receipt_paths[f"{mode}_run_{index}"] = path
    shard = report["notebook"]["shard_index"]
    start = shard * 317
    mode = next((mode for mode, panel in (("p50", p50), ("p30", p30))
                 if cli == panel[start:start + 317]), None)
    if mode is None:
        raise ValueError("Notebook CLI reference is not an actual complete P50/P30 shard")
    seconds = 50 if mode == "p50" else 30
    for label, path, rows in (("notebook_run", args.notebook_run, notebook),
                              ("notebook_cli_run", args.notebook_cli_run, cli)):
        run_binding(path, rows, release_sha, seconds=seconds, shard=shard)
        receipt_paths[label] = path
    # Both executions must derive their time from their own runtime traces.
    for label, output in (("notebook", args.notebook), ("notebook_cli", args.notebook_cli)):
        trace_path = output.with_suffix(".traces.jsonl")
        traces = [json.loads(line) for line in trace_path.read_text().splitlines()]
        rows = notebook if label == "notebook" else cli
        aligned(rows, traces, 317)
        for row, trace in zip(rows, traces, strict=True):
            elapsed = trace.get("elapsed_seconds")
            if (type(elapsed) not in (float, int) or not math.isfinite(elapsed)
                    or not 0 <= elapsed <= seconds or int(elapsed * 1000) != row["time"]
                    or trace.get("watchdog_seconds") != seconds):
                raise ValueError("Notebook/CLI time is not independently measured under its watchdog")
        receipt_paths[label + "_traces"] = trace_path
    report["notebook_execution"] = notebook_execution(
        args.notebook_source, args.executed_notebook,
        release["source_sha256"]["predict_notebook.ipynb"],
    )
    receipt_paths.update(notebook_source=args.notebook_source,
                         executed_notebook=args.executed_notebook)
    report["runtime_binding"] = {"status": "PASS", "release_sha256": release_sha,
                                 "notebook_mode": mode, "gpu_measurement": True}
    report["files_sha256"].update(
        {key: hashlib.sha256(path.read_bytes()).hexdigest() for key, path in receipt_paths.items()}
    )
    report["kit_validation"] = {}
    for label, path in (("p50", args.p50), ("p30", args.p30), ("notebook", args.notebook)):
        validation = subprocess.run(
            [sys.executable, "-m", "zaic_tools", "--split", "public_test",
             "--root", str(args.data_root.resolve()), "--validate", str(path.resolve())],
            cwd=args.data_root.resolve() / "public_test",
            capture_output=True, text=True, check=False, timeout=120,
        )
        log = args.output.parent / (args.output.stem + "-" + label + "-kit.log")
        log.write_text(validation.stdout + validation.stderr)
        report["kit_validation"][label] = {
            "exit_code": validation.returncode,
            "log_sha256": hashlib.sha256(log.read_bytes()).hexdigest(),
            "prediction_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    passed = (report["p50"]["all_identical"] and report["p30"]["production_evidence_pass"]
              and report["notebook"]["all_predictions_identical"]
              and all(v["exit_code"] == 0 for v in report["kit_validation"].values()))
    report.update(format="v24-full634-parity", status="PASS" if passed else "FAIL",
                  qualified_release_sha256=release_sha)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("reference", "p50", "p30", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--p30-traces", type=Path, required=True)
    parser.add_argument("--notebook", type=Path)
    parser.add_argument("--notebook-cli", type=Path)
    parser.add_argument("--qualified-release", type=Path)
    parser.add_argument("--p50-runs", type=Path, nargs=2)
    parser.add_argument("--p30-runs", type=Path, nargs=2)
    for name in ("notebook-run", "notebook-cli-run", "notebook-source", "executed-notebook", "data-root"):
        parser.add_argument("--" + name, type=Path)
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
    binding = [args.qualified_release, args.p50_runs, args.p30_runs, args.notebook_run,
               args.notebook_cli_run, args.notebook_source, args.executed_notebook, args.data_root]
    if any(binding):
        if not all(binding) or not args.notebook:
            raise ValueError("Sealable parity requires every frozen runtime, notebook and kit receipt")
        bind_qualification(args, report, p50, p30, cli, notebook)
    atomic_json(args.output, report)
    print(json.dumps({"p50_identical": report["p50"]["identical"],
                      "p30_deadline_prefixes": len(report["p30"]["deadline_prefixes"]),
                      "p30_unexpected": len(report["p30"]["unexpected"])}))


if __name__ == "__main__":
    main()
