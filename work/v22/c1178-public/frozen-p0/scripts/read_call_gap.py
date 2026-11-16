"""Aggregate read-call gaps on fixed dev-A gold and original-train policy."""

import argparse
import hashlib
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from lifemate.data import make_input, read_jsonl, select_rows, tools_from_catalog
from lifemate.evaluate import call_matches


def read_role(calls, index, catalog):
    kinds = [catalog.get(c["name"], {}).get("kind") for c in calls]
    if "write" in kinds[index + 1 :]:
        return "before_write"
    if "write" in kinds[:index]:
        return "after_write"
    return "with_meta" if "meta" in kinds else "information_only"


def matched_gold_indices(predicted, gold, catalog):
    """Maximum one-to-one matches; repeated calls cannot reuse one prediction."""
    assigned = {}

    def visit(i, seen):
        for j, actual in enumerate(predicted):
            if j in seen or not call_matches(actual, gold[i], catalog):
                continue
            seen.add(j)
            if j not in assigned or visit(assigned[j], seen):
                assigned[j] = i
                return True
        return False

    for i in range(len(gold)):
        visit(i, set())
    return set(assigned.values())


def policy(rows, catalog):
    counts, roles = Counter(), Counter()
    for row in rows:
        calls = row["label"]["tool_calls"]
        reads = [i for i, c in enumerate(calls) if catalog[c["name"]]["kind"] == "read"]
        counts["samples"] += 1
        counts["samples_with_reads"] += bool(reads)
        counts["read_calls"] += len(reads)
        counts["samples_with_multiple_reads"] += len(reads) > 1
        visible = json.dumps(make_input(row, "train"), ensure_ascii=False)
        for i in reads:
            roles[read_role(calls, i, catalog)] += 1
        for i, call in enumerate(calls):
            if catalog[call["name"]]["kind"] != "write":
                continue
            props = catalog[call["name"]]["parameters"].get("properties", {})
            refs = [
                v
                for k, v in call.get("arguments", {}).items()
                if props.get(k, {}).get("x-ref") and isinstance(v, str) and v
            ]
            counts["writes_with_visible_reference_and_prior_read"] += bool(
                refs and all(v in visible for v in refs) and any(j < i for j in reads)
            )
    return {**counts, "read_roles": dict(roles)}


def gaps(rows, predictions, traces, metrics, catalog):
    ids = [r["id"] for r in rows]
    if any(
        [r["id"] for r in values] != ids
        for values in (predictions, traces, metrics["details"])
    ):
        raise ValueError("Requires identical complete ordered IDs")
    counts, roles, stops = Counter(), defaultdict(Counter), Counter()
    for row, pred, trace, detail in zip(
        rows, predictions, traces, metrics["details"], strict=True
    ):
        gold, actual = row["label"]["tool_calls"], pred["tool_calls"]
        if len(actual) != trace["executed_call_count"]:
            raise ValueError("Actual-call accounting differs")
        reads = [i for i, c in enumerate(gold) if catalog[c["name"]]["kind"] == "read"]
        matched = matched_gold_indices(actual, gold, catalog)
        missing = [i for i in reads if i not in matched]
        counts["samples"] += 1
        counts["gold_read_calls"] += len(reads)
        counts["unmatched_read_calls"] += len(missing)
        counts["samples_with_unmatched_reads"] += bool(missing)
        if missing:
            stops[trace.get("stop_reason", "unknown")] += 1
            counts["missing_read_samples_with_no_calls"] += not actual
            counts["missing_read_samples_with_some_calls"] += bool(actual)
            counts["missing_read_samples_with_history"] += bool(row.get("history"))
            counts["missing_read_samples_timed_out"] += bool(trace.get("timed_out"))
        partial = detail["state_match"] and detail["score"] < 1
        counts["state_match_partial_score"] += partial
        counts["state_match_partial_fewer_calls"] += partial and len(actual) < len(gold)
        counts["state_match_partial_more_calls"] += partial and len(actual) > len(gold)
        counts["state_match_partial_equal_calls"] += partial and len(actual) == len(
            gold
        )
        counts["zero_calls_read_only_gold"] += bool(
            reads and len(reads) == len(gold) and not actual
        )
        for i in reads:
            c = roles[read_role(gold, i, catalog)]
            c["gold"] += 1
            c["matched"] += i in matched
            c["unmatched"] += i not in matched
        # Name-only multiset matching separates absent calls from wrong arguments.
        gold_names = Counter(gold[i]["name"] for i in reads)
        actual_names = Counter(
            c["name"]
            for c in actual
            if catalog.get(c["name"], {}).get("kind") == "read"
        )
        name_matches = sum((gold_names & actual_names).values())
        counts["read_name_or_count_absent"] += len(reads) - name_matches
        counts["read_arguments_mismatched"] += name_matches - len(set(reads) & matched)
    return {
        **counts,
        "read_roles": {k: dict(v) for k, v in roles.items()},
        "missing_read_stop_reasons": dict(stops),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--root",
        default=os.getenv("LIFEMATE_DATA_ROOT"),
        required=not bool(os.getenv("LIFEMATE_DATA_ROOT")),
    )
    p.add_argument("--gold", default="outputs/m4-l5-gold-v5-01")
    p.add_argument("--output", default="research/lifemate/read-call-gap-v7.json")
    args = p.parse_args()
    output = Path(args.output)
    if output.exists() or output.is_absolute():
        p.error("Use a fresh repository-relative output")
    rows = select_rows(args.root, "train", "outputs/dev-ab.json", "dev-A")
    train = select_rows(args.root, "train", "outputs/splits.json", "train")
    meta = json.loads(Path(args.gold + ".run.json").read_text())
    selection = hashlib.sha256("\n".join(r["id"] for r in rows).encode()).hexdigest()
    if (
        len(rows) != 152
        or len(train) != 1081
        or meta["status"] != "complete"
        or meta["mode"] != "gold-transcript-train-diagnostic"
        or meta["selection_sha256"] != selection
    ):
        raise ValueError("Only full fixed dev-A gold and original train are allowed")
    catalog = tools_from_catalog(args.root, "train")
    report = {
        "kind": "v7-A4-read-call-gap; aggregate CPU analysis, no model run",
        "control": args.gold,
        "train_policy": policy(train, catalog),
        "dev_a_gold": gaps(
            rows,
            read_jsonl(args.gold + ".jsonl"),
            read_jsonl(args.gold + ".traces.jsonl"),
            json.loads(Path(args.gold + ".metrics.json").read_text()),
            catalog,
        ),
        "limitations": "Read roles derive from gold call order, not proven intent or cause. No dev-B, validation, public predictions, new inference or hidden environment accessed.",
        "source_sha256": {
            f: hashlib.sha256(Path(f).read_bytes()).hexdigest()
            for f in [
                "scripts/read_call_gap.py",
                "outputs/splits.json",
                "outputs/dev-ab.json",
                *[
                    args.gold + s
                    for s in (".run.json", ".jsonl", ".traces.jsonl", ".metrics.json")
                ],
            ]
        },
    }
    # One top-level field per line keeps the shareable report within 40 lines.
    output.write_text(
        "{\n"
        + ",\n".join(
            "  " + json.dumps(k) + ": " + json.dumps(v, ensure_ascii=False)
            for k, v in report.items()
        )
        + "\n}\n"
    )
    print(
        json.dumps(
            {k: v for k, v in report.items() if k != "source_sha256"},
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
