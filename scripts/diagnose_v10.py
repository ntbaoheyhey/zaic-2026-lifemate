"""Reproducible, label-aware local diagnostics. Never an inference/submission path.

Only the original train partition and dev-A may be selected. Outputs containing
calls/transcripts stay ignored locally; committed reports contain aggregates.
"""

from __future__ import annotations

import argparse
import collections
import copy
import hashlib
import json
from pathlib import Path

from lifemate.data import load_runtime, read_jsonl, select_rows, tools_from_catalog
from lifemate.evaluate import call_matches, evaluate_train, score_calls
from lifemate.run_io import atomic_json


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def selected(root, partition):
    if partition not in {"train", "dev-A", "train-heldout"}:
        raise ValueError("D diagnostics exclude dev-B, validation and public")
    if partition == "train-heldout":
        ids = json.loads(
            Path("outputs/v8-r-agent-heldout-150-01/manifest.json").read_text()
        )["ids"]
        pool = {r["id"]: r for r in selected(root, "train")}
        if not set(ids) <= pool.keys():
            raise ValueError("Heldout is not inside the train partition")
        return [pool[i] for i in ids]
    return select_rows(
        root,
        "train",
        "outputs/splits.json" if partition == "train" else "outputs/dev-ab.json",
        partition,
    )


def replay(row, calls, catalog, runtime, root):
    """Exactly one fresh ToolEnv for this diagnostic intervention/sample."""
    env = runtime.ToolEnv("train", row["id"], root=root)
    expected = copy.deepcopy(env.get_state())
    expected.update(copy.deepcopy(row["label"]["final_state"]))
    results = [env.call(c["name"], c.get("arguments", {})) for c in calls]
    actual = env.get_tool_calls()
    state_ok = env.get_state_hash() == runtime.state_hash(expected)
    return {
        "id": row["id"],
        "score": score_calls(actual, row["label"]["tool_calls"], catalog, state_ok),
        "state_match": state_ok,
        "state_hash": env.get_state_hash(),
        "actual_calls": actual,
        "results": results,
        "rejections": sum(r.get("ok") is False for r in results),
    }


def gold_audit(root, output):
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    report = {"scope": "all original-train partition plus dev-A; no dev-B/validation"}
    for partition in ("train", "dev-A"):
        rows = selected(root, partition)
        details = []
        for row in rows:
            result = replay(row, row["label"]["tool_calls"], catalog, runtime, root)
            result["results_match"] = (
                result.pop("results") == row["label"]["tool_results"]
            )
            result["call_log_match"] = (
                result.pop("actual_calls") == row["label"]["tool_calls"]
            )
            details.append(result)
        report[partition] = {
            "samples": len(rows),
            "score": 100 * sum(d["score"] for d in details) / len(rows),
            "state_matches": sum(d["state_match"] for d in details),
            "rejections": sum(d["rejections"] for d in details),
            "mismatches": [
                d
                for d in details
                if not all(
                    [
                        d["score"] == 1,
                        d["state_match"],
                        d["results_match"],
                        d["call_log_match"],
                    ]
                )
            ],
        }
    atomic_json(output, report)
    return report


def argument_subtype(pred, gold, catalog):
    pa, ga = pred.get("arguments", {}), gold.get("arguments", {})
    props = catalog.get(gold["name"], {}).get("parameters", {}).get("properties", {})
    diffs = sorted(k for k in pa.keys() | ga.keys() if pa.get(k) != ga.get(k))
    for kind in ("entity", "time", "number", "unit", "enum", "normalization"):
        for key in diffs:
            schema = props.get(key, {})
            if kind == "entity" and (schema.get("x-ref") or key.endswith("_id")):
                return kind
            if kind == "time" and any(
                s in key for s in ("date", "time", "start", "end", "day")
            ):
                return kind
            if kind == "number" and schema.get("type") in {"integer", "number"}:
                return kind
            if kind == "unit" and "unit" in key:
                return kind
            if kind == "enum" and "enum" in schema:
                return kind
    return "normalization"


def classify(pred, gold, detail, catalog):
    """One reproducible primary label, not a claim of a unique causal mechanism."""
    if detail.get("score_with_recorded_timeouts", detail["score"]) == 1:
        return "correct", None
    if not pred and gold:
        return "false_empty", None
    if not gold and pred:
        return "extra_calls", None
    if detail.get("execution_error") or detail.get("hash_valid") is False:
        return "env_or_scorer", None
    pn, gn = (
        collections.Counter(c["name"] for c in pred),
        collections.Counter(c["name"] for c in gold),
    )
    extra, missing = pn - gn, gn - pn
    if extra and not missing:
        return "extra_calls", None
    if (
        missing
        and not extra
        and all(catalog.get(n, {}).get("kind") == "read" for n in missing)
    ):
        return "missing_read", None
    if extra:
        return "wrong_tool", None
    for p in pred:
        candidates = [g for g in gold if g["name"] == p["name"]]
        if candidates and not any(call_matches(p, g, catalog) for g in candidates):
            g = min(
                candidates,
                key=lambda g: sum(
                    p.get("arguments", {}).get(k) != v
                    for k, v in g.get("arguments", {}).items()
                ),
            )
            return "wrong_argument", argument_subtype(p, g, catalog)
    if missing:
        if "sys.ask_missing_info" in missing:
            return "needs_clarification", None
        return "intent_or_incomplete", None
    return "order_or_state", None


def oracle_args(pred, gold):
    """Replace arguments by same-tool occurrence; retain tool sequence/count."""
    pools = collections.defaultdict(list)
    for g in gold:
        pools[g["name"]].append(g)
    out = []
    for p in pred:
        queue = pools[p["name"]]
        out.append(copy.deepcopy(queue.pop(0) if queue else p))
    return out


def oracle_names(pred, gold):
    """Position-wise name oracle only; preserve every argument/count."""
    return [
        dict(copy.deepcopy(p), name=gold[i]["name"])
        if i < len(gold)
        else copy.deepcopy(p)
        for i, p in enumerate(pred)
    ]


def evaluate_arm(root, predictions, partition, output):
    rows = selected(root, partition)
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    preds = read_jsonl(predictions)
    traces = {r["id"]: r for r in read_jsonl(predictions.with_suffix(".traces.jsonl"))}
    if {r["id"] for r in preds} != {r["id"] for r in rows}:
        raise ValueError("Complete identical partition required")
    metrics = evaluate_train(rows, preds, catalog, runtime, root, traces)
    by_id = {r["id"]: r for r in preds}
    details = {r["id"]: r for r in metrics["details"]}
    labels, counterfactuals = (
        [],
        {k: [] for k in ("name_only", "argument_only", "best_prefix")},
    )
    for row in rows:
        p, g = by_id[row["id"]]["tool_calls"], row["label"]["tool_calls"]
        detail = details[row["id"]]
        category, subtype = classify(p, g, detail, catalog)
        labels.append(
            {
                "id": row["id"],
                "category": category,
                "subtype": subtype,
                "score": detail["score_with_recorded_timeouts"],
                "request": row["audio_text"],
                "predicted_calls": p,
                "gold_calls": g,
                "stop_reason": traces[row["id"]].get("stop_reason"),
                "timed_out": detail["timed_out"],
                "state_match": detail["state_match"],
            }
        )
        variants = {"name_only": oracle_names(p, g), "argument_only": oracle_args(p, g)}
        for name, calls in variants.items():
            value = replay(row, calls, catalog, runtime, root)
            counterfactuals[name].append(
                {
                    "id": row["id"],
                    "score": value["score"],
                    "state_match": value["state_match"],
                }
            )
        # Independent replay per candidate prefix, for offline oracle diagnosis only.
        prefixes = [
            replay(row, p[:i], catalog, runtime, root) for i in range(len(p) + 1)
        ]
        best = max(prefixes, key=lambda x: x["score"])
        counterfactuals["best_prefix"].append(
            {
                "id": row["id"],
                "score": best["score"],
                "state_match": best["state_match"],
            }
        )
    label_path = output.with_suffix(".labels.jsonl")
    label_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in labels)
    )
    counts = collections.Counter(r["category"] for r in labels)
    groups = {}
    for category, count in counts.items():
        group = [r for r in labels if r["category"] == category]
        groups[category] = {
            "samples": count,
            "percent": 100 * count / len(rows),
            "gold_replacement_upper_bound_points": 100
            * sum(1 - r["score"] for r in group)
            / len(rows),
        }
    report = {
        "predictions": str(predictions),
        "sha256": digest(predictions),
        "partition": partition,
        "metrics": metrics,
        "groups": groups,
        "labels": str(label_path),
        "counterfactuals": {
            k: {"score": 100 * sum(r["score"] for r in v) / len(rows), "details": v}
            for k, v in counterfactuals.items()
        },
        "caveat": "Oracle replay excludes latency; grouped full-gold replacement is an upper bound, not a deployable causal fix. Prefix/name/argument probes are independent, not additive.",
    }
    atomic_json(output, report)
    return {
        "samples": len(rows),
        "score": metrics["score_with_recorded_timeouts"],
        "groups": groups,
        "counterfactuals": {
            k: v["score"] for k, v in report["counterfactuals"].items()
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["gold-replay", "arm"])
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--predictions", type=Path)
    parser.add_argument(
        "--partition", choices=["train", "dev-A", "train-heldout"], default="dev-A"
    )
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Do not overwrite prior diagnostic outputs")
    if args.mode == "gold-replay":
        result = gold_audit(args.root, args.output)
    else:
        result = evaluate_arm(args.root, args.predictions, args.partition, args.output)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
