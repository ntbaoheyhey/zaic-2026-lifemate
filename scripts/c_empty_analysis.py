"""Analysis-only aggregates of retained calls; never labels or training examples."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import unicodedata
from collections import Counter
from pathlib import Path

NEW_APPS = {
    "grocery",
    "recipes",
    "parking",
    "public_transit",
    "pantry",
    "train_bus_tickets",
    "ecommerce",
    "event_tickets",
    "stocks",
    "translator",
    "habit_tracker",
}
CONDITIONS = ("nếu", "trừ", "chỉ", "rẻ nhất", "còn")


def load_map(paths):
    rows = {}
    for path in paths:
        for line in Path(path).read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row["id"] in rows:
                raise ValueError("Repeated source identifier")
            rows[row["id"]] = row
    return rows


def normalized(text):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold()))


def current_text(trace, source_id):
    segments = [
        s for s in trace.get("asr_segments", []) if Path(s["audio"]).stem == source_id
    ]
    if len(segments) > 1:
        raise ValueError("Repeated current-turn transcript")
    return segments[0]["text"] if segments else None


def distribution(values):
    if not values:
        return {"n": 0, "min": None, "median": None, "max": None}
    return {
        "n": len(values),
        "min": min(values),
        "median": statistics.median(values),
        "max": max(values),
    }


def analyse(samples, predictions, traces, specs):
    if set(samples) != set(predictions) or set(samples) != set(traces):
        raise ValueError("Samples, predictions and traces must have identical coverage")
    details = []
    for sid in sorted(samples):
        sample, prediction, trace = samples[sid], predictions[sid], traces[sid]
        calls = prediction["tool_calls"]
        if any(c["name"] not in specs for c in calls):
            raise ValueError("Call missing from official tool specifications")
        actual = [
            step["executed"] for step in trace.get("trace", []) if step.get("executed")
        ]
        if actual != calls:
            raise ValueError("Prediction does not match recorded executed calls")
        text = current_text(trace, sid)
        writes = [c for c in calls if specs[c["name"]].get("kind") == "write"]
        reads = [c for c in calls if specs[c["name"]].get("kind") == "read"]
        installed = set(sample["context"]["installed_apps"])
        final_ask = bool(calls and calls[-1]["name"] == "sys.ask_missing_info")
        ask = calls[-1]["arguments"] if final_ask else {}
        target = specs.get(ask.get("tool_name"), {})
        parameters = target.get("parameters", {})
        invalid_ask_params = sorted(
            set(ask.get("params", [])) - set(parameters.get("properties", {}))
        )
        old_writes = [c for c in writes if c["name"].split(".")[0] not in NEW_APPS]
        matching = [
            word
            for word in CONDITIONS
            if " " + word + " " in " " + normalized(text or "") + " "
        ]
        details.append(
            {
                "id": sid,
                "empty": not calls,
                "text": text,
                "characters": len(text) if text is not None else None,
                "syllables": len(normalized(text).split())
                if text is not None
                else None,
                "history_entries": len(sample["history"]),
                "history_user_turns": sum(
                    t["role"] == "user" for t in sample["history"]
                ),
                "installed_new_apps": sorted(installed & NEW_APPS),
                "installed_apps": sorted(installed),
                "calls": calls,
                "reads": len(reads),
                "writes": len(writes),
                "single_read_stop": len(calls) == 1 and len(reads) == 1,
                "read_without_write_or_ask": bool(
                    reads and not writes and not final_ask
                ),
                "final_ask": final_ask,
                "ask_after_read": final_ask and bool(reads),
                "ask_target": ask.get("tool_name"),
                "ask_params": ask.get("params", []),
                "invalid_ask_params": invalid_ask_params,
                "old_write_with_new_installed": bool(
                    old_writes and installed & NEW_APPS
                ),
                "old_write_names": sorted({c["name"] for c in old_writes}),
                "conditions": matching,
                "timed_out": bool(
                    trace.get("timed_out") or trace.get("watchdog_fired")
                ),
                "execution_error": bool(trace.get("execution_error")),
                "stop_reason": trace.get("stop_reason"),
                "history_asr": [
                    s["text"]
                    for s in trace.get("asr_segments", [])
                    if Path(s["audio"]).stem != sid
                ],
                "history_assistant": [
                    t for t in sample["history"] if t["role"] == "assistant"
                ],
            }
        )
    empty = [r for r in details if r["empty"]]
    summary = {
        "samples": len(details),
        "empty": len(empty),
        "nonempty": len(details) - len(empty),
        "old_apps_only": sum(not r["installed_new_apps"] for r in details),
        "with_new_app": sum(bool(r["installed_new_apps"]) for r in details),
        "empty_timeouts": sum(r["timed_out"] for r in empty),
        "recorded_execution_errors": sum(r["execution_error"] for r in details),
        "empty_execution_errors": sum(r["execution_error"] for r in empty),
        "empty_stop_reasons": dict(Counter(r["stop_reason"] for r in empty)),
        "empty_old_apps_only": sum(not r["installed_new_apps"] for r in empty),
        "empty_with_new_app": sum(bool(r["installed_new_apps"]) for r in empty),
        "empty_missing_current_transcript": sum(r["text"] is None for r in empty),
        "empty_blank_current_transcript": sum(r["text"] == "" for r in empty),
        "empty_lengths": {
            k: distribution([r[k] for r in empty if r[k] is not None])
            for k in (
                "characters",
                "syllables",
                "history_entries",
                "history_user_turns",
            )
        },
        "empty_history_distribution": dict(
            sorted(Counter(r["history_user_turns"] for r in empty).items())
        ),
        "per_installed_new_app": {
            app: {
                "installed": sum(app in r["installed_new_apps"] for r in details),
                "empty": sum(app in r["installed_new_apps"] for r in empty),
            }
            for app in sorted(NEW_APPS)
        },
        "nonempty_signals": {
            key: sum(r[key] for r in details if not r["empty"])
            for key in (
                "final_ask",
                "ask_after_read",
                "single_read_stop",
                "read_without_write_or_ask",
                "old_write_with_new_installed",
            )
        },
        "ask_invalid_parameter_samples": sum(
            bool(r["invalid_ask_params"]) for r in details
        ),
        "ask_target_app_distribution": dict(
            Counter(r["ask_target"].split(".")[0] for r in details if r["final_ask"])
        ),
        "ask_parameter_distribution": dict(
            Counter(p for r in details for p in r["ask_params"])
        ),
        "condition_writes_nonempty": {
            word: dict(
                sorted(
                    Counter(
                        "0" if r["writes"] == 0 else "1" if r["writes"] == 1 else "2+"
                        for r in details
                        if word in r["conditions"] and not r["empty"]
                    ).items()
                )
            )
            for word in CONDITIONS
        },
    }
    return details, summary


def compare(first, second):
    a = {r["id"] for r in first if r["empty"]}
    b = {r["id"] for r in second if r["empty"]}
    return {
        "both": len(a & b),
        "only_e4": len(a - b),
        "only_e6": len(b - a),
        "union": len(a | b),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=Path, required=True)
    parser.add_argument("--e4", type=Path, required=True)
    parser.add_argument("--e6", type=Path, required=True)
    parser.add_argument("--e4-traces", type=Path, nargs="+", required=True)
    parser.add_argument("--e6-traces", type=Path, nargs="+", required=True)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.name != "analysis-public":
        raise ValueError(
            "Per-source diagnostics belong only in the analysis quarantine"
        )
    args.output.mkdir(parents=True, exist_ok=True)
    samples = load_map([args.samples])
    catalog = json.loads(args.catalog.read_text())
    specs = {t["name"]: t for app in catalog["apps"] for t in app["tools"]}
    e4, a = analyse(samples, load_map([args.e4]), load_map(args.e4_traces), specs)
    e6, b = analyse(samples, load_map([args.e6]), load_map(args.e6_traces), specs)
    files = [
        args.samples,
        args.e4,
        args.e6,
        args.catalog,
        *args.e4_traces,
        *args.e6_traces,
    ]
    report = {
        "analysis_only": True,
        "no_reference_labels": True,
        "e4": a,
        "e6": b,
        "overlap": compare(e4, e6),
        "input_sha256": {
            str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files
        },
    }
    (args.output / "c11-aggregate.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    for name, rows in (("e4", e4), ("e6", e6)):
        (args.output / f"c11-{name}-details.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        )
    print(
        json.dumps({k: report[k] for k in ("e4", "e6", "overlap")}, ensure_ascii=False)
    )


if __name__ == "__main__":
    main()
