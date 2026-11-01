"""Train-only aggregate diagnosis. Detail stays local; stdout is <=40 lines."""

import argparse
import hashlib
import json
import math
import random
import statistics
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from autopilot_state import reserve_run

from lifemate.data import (
    load_runtime,
    make_input,
    read_jsonl,
    select_rows,
    tools_from_catalog,
)
from lifemate.evaluate import call_matches, evaluate_train, maximum_matches, token_f1
from lifemate.run_io import atomic_json


def kind(call, catalog):
    return catalog.get(call["name"], {}).get("kind", "unknown")


def gold_category(calls, catalog):
    if not calls:
        return "empty"
    ask = sum(c["name"] == "sys.ask_missing_info" for c in calls)
    if ask:
        return "ask_only" if ask == len(calls) else "ask_plus_action"
    return (
        "has_write" if any(kind(c, catalog) == "write" for c in calls) else "read_only"
    )


def effective(detail):
    return detail.get(
        "score_with_recorded_timeouts",
        0
        if detail.get("timed_out") or detail.get("execution_error")
        else detail["score"],
    )


def percentile(values, q):
    ordered = sorted(values)
    if not ordered:
        return None
    pos = q * (len(ordered) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)


def paired_bootstrap(control, candidate, repeats=1000, seed=2026):
    a = {d["id"]: d for d in control["details"]}
    b = {d["id"]: d for d in candidate["details"]}
    if a.keys() != b.keys() or not a:
        raise ValueError("Paired comparison requires identical nonempty ID sets")
    ids = sorted(a)
    delta = [100 * (effective(b[i]) - effective(a[i])) for i in ids]
    rng = random.Random(seed)
    means = [sum(rng.choice(delta) for _ in delta) / len(delta) for _ in range(repeats)]
    return {
        "samples": len(ids),
        "delta_points": statistics.mean(delta),
        "ci95": [percentile(means, 0.025), percentile(means, 0.975)],
        "bootstrap_repeats": repeats,
        "seed": seed,
        "higher": sum(x > 0 for x in delta),
        "lower": sum(x < 0 for x in delta),
        "equal": sum(x == 0 for x in delta),
        "state_fixed": sum(
            b[i]["state_match"] and not a[i]["state_match"] for i in ids
        ),
        "state_regressed": sum(
            a[i]["state_match"] and not b[i]["state_match"] for i in ids
        ),
    }


def validation_group(message):
    if message.startswith("Ungrounded"):
        return "ungrounded_reference"
    if message.startswith("Tool is not available"):
        return "unavailable_tool"
    if message.startswith(
        (
            "Expecting",
            "Extra data",
            "Unterminated",
            "Return ",
            "Empty ",
            "Unclosed",
            "Too many",
            "done must",
        )
    ):
        return "json_or_output_shape"
    return "argument_schema"


def extra_optional(pred, gold, catalog):
    if pred["name"] != gold["name"]:
        return False
    pa, ga = pred.get("arguments", {}), gold.get("arguments", {})
    extras = pa.keys() - ga.keys()
    required = set(
        catalog.get(pred["name"], {}).get("parameters", {}).get("required", [])
    )
    return bool(
        extras
        and not extras & required
        and ga.keys() <= pa.keys()
        and call_matches(
            {"name": pred["name"], "arguments": {k: pa[k] for k in ga}}, gold, catalog
        )
    )


def taxonomy(row, pred, detail, trace, catalog):
    """Heuristic flags, not ground-truth causal labels; multiple may coexist."""
    gold, calls = row["label"]["tool_calls"], pred["tool_calls"]
    flags = set()
    if detail.get("timed_out"):
        flags.add("timeout")
    if detail.get("execution_error"):
        flags.add("execution_error")
    if gold and not calls and trace.get("stop_reason") in {"done", "final_text"}:
        flags.add("possible_premature_stop")
    for call_kind in ("read", "write", "meta"):
        gc = [c for c in gold if kind(c, catalog) == call_kind]
        pc = [c for c in calls if kind(c, catalog) == call_kind]
        matches = maximum_matches(pc, gc, catalog)
        if matches < len(gc):
            flags.add("missing_" + call_kind)
        if matches < len(pc):
            flags.add("extra_or_mismatched_" + call_kind)
    prior = [
        c
        for turn in row.get("history", [])
        if turn.get("role") == "assistant"
        for c in turn.get("tool_calls", [])
    ]
    optional, wrong_names = 0, 0
    for call in calls:
        same = [g for g in gold if g["name"] == call["name"]]
        if not same:
            wrong_names += 1
            flags.add("tool_name_not_in_gold")
        if any(extra_optional(call, g, catalog) for g in same):
            optional += 1
            flags.add("extra_optional_argument")
        if any(call_matches(call, g, catalog) for g in same):
            continue
        if call["name"] == "sys.ask_missing_info":
            flags.add("unmatched_missing_info")
        if call in prior:
            flags.add("possible_history_replay")
        if same:
            pa = call.get("arguments", {})
            props = (
                catalog.get(call["name"], {})
                .get("parameters", {})
                .get("properties", {})
            )
            nearest = min(
                same, key=lambda g: len(pa.keys() ^ g.get("arguments", {}).keys())
            )
            ga = nearest.get("arguments", {})
            for k in pa.keys() | ga.keys():
                if props.get(k, {}).get("x-match") == "fuzzy":
                    if k not in pa or k not in ga or token_f1(pa[k], ga[k]) <= 0.6:
                        flags.add("possible_fuzzy_argument_mismatch")
                elif (
                    k not in pa
                    or k not in ga
                    or json.dumps(pa[k], sort_keys=True)
                    != json.dumps(ga[k], sort_keys=True)
                ):
                    flags.add("possible_nonfuzzy_argument_mismatch")
    return sorted(flags), optional, wrong_names


def rare_ids(rows, train_rows):
    counts = Counter(
        app
        for row in train_rows
        for app in {c["name"].split(".")[0] for c in row["label"]["tool_calls"]}
        if app != "sys"
    )
    chosen = set(
        sorted(counts, key=lambda app: (counts[app], app))[
            : math.ceil(len(counts) * 0.2)
        ]
    )
    selected = {
        r["id"]
        for r in rows
        if any(c["name"].split(".")[0] in chosen for c in r["label"]["tool_calls"])
    }
    return selected, {
        "method": "lowest 20 percent of train app sample-frequencies; deterministic tie-break",
        "apps": sorted(chosen),
        "samples": len(selected),
    }


def summarize_run(rows, predictions, traces, metrics, catalog, rare):
    by_pred = {r["id"]: r for r in predictions}
    by_trace = {r["id"]: r for r in traces}
    details = {r["id"]: r for r in metrics["details"]}
    if set(details) != {r["id"] for r in rows}:
        raise ValueError("Metrics do not cover exactly the selected manifest")
    groups, early, errors, flags = defaultdict(list), Counter(), Counter(), Counter()
    totals, matched = Counter(), Counter()
    model_steps = known_finish = truncated = 0
    sample_detail = []
    for row in rows:
        ident = row["id"]
        d = details[ident]
        pred = by_pred.get(ident, {"tool_calls": []})
        t = by_trace.get(ident, {})
        calls = row["label"]["tool_calls"]
        category = gold_category(calls, catalog)
        groups[category].append(d)
        if any(kind(c, catalog) == "write" for c in calls):
            groups["contains_write_including_ask"].append(d)
        if ident in rare:
            groups["dev-A-rare"].append(d)
        turns = {}
        for event in t.get("trace", []):
            if "step" in event:
                turns.setdefault(event["step"], event)
            if event.get("validation_error"):
                errors[validation_group(event["validation_error"])] += 1
        model_steps += len(turns)
        known_finish += sum(e.get("finish_reason") is not None for e in turns.values())
        truncated += sum(e.get("finish_reason") == "length" for e in turns.values())
        if (
            turns
            and max(turns) == 0
            and not pred["tool_calls"]
            and t.get("stop_reason") in {"done", "final_text"}
        ):
            early[f"{category}|history={bool(row.get('history'))}"] += 1
        for call_kind in ("read", "write", "meta"):
            gc = [c for c in calls if kind(c, catalog) == call_kind]
            pc = [c for c in pred["tool_calls"] if kind(c, catalog) == call_kind]
            totals[call_kind] += len(gc)
            matched[call_kind] += maximum_matches(pc, gc, catalog)
        tags, extra, names = (
            taxonomy(row, pred, d, t, catalog) if effective(d) < 1 else ([], 0, 0)
        )
        flags.update(tags)
        sample_detail.append(
            {
                "id": ident,
                "gold_category": category,
                "score": effective(d),
                "state_match": d["state_match"],
                "predicted_calls": len(pred["tool_calls"]),
                "gold_calls": len(calls),
                "matched_calls": d.get("matched_calls", 0),
                "extra_optional_args_calls": extra,
                "names_not_in_gold": names,
                "heuristic_flags": tags,
            }
        )
    group_summary = {
        k: {
            "samples": len(v),
            "score": 100 * statistics.mean(effective(d) for d in v),
            "state_matches": sum(d["state_match"] for d in v),
            "full_score_samples": sum(effective(d) == 1 for d in v),
        }
        for k, v in groups.items()
    }
    times = sorted(t["elapsed_seconds"] for t in traces if "elapsed_seconds" in t)
    summary = {
        "samples": len(rows),
        "score": metrics["score_with_recorded_timeouts"],
        "semantic_proxy_score": metrics["score"],
        "state_match_rate": metrics["state_match_rate"],
        "timeouts": metrics["timeouts"],
        "execution_errors": metrics["execution_errors"],
        "groups": group_summary,
        "step0_empty_stop": dict(early),
        "call_recall": {
            k: {
                "matched": matched[k],
                "gold": totals[k],
                "recall": matched[k] / totals[k] if totals[k] else None,
            }
            for k in ("read", "write", "meta")
        },
        "validation_errors": dict(errors),
        "heuristic_taxonomy": dict(flags),
        "recorded_model_steps": model_steps,
        "finish_reason_known_steps": known_finish,
        "truncated_steps": truncated,
        "truncation_rate_known_steps": truncated / known_finish
        if known_finish
        else None,
        "median_seconds": statistics.median(times) if times else None,
        "p95_seconds": times[math.ceil(len(times) * 0.95) - 1] if times else None,
    }
    return summary, sample_detail


def train_policy(rows, catalog):
    positions, companions = Counter(), Counter()
    reads_with_known_refs = writes = 0
    for row in rows:
        calls = row["label"]["tool_calls"]
        visible = json.dumps(make_input(row, "train"), ensure_ascii=False)
        for index, call in enumerate(calls):
            if call["name"] == "sys.ask_missing_info":
                positions[f"{index}/{len(calls)}"] += 1
                companions.update(
                    kind(c, catalog) for j, c in enumerate(calls) if j != index
                )
            if kind(call, catalog) == "write":
                writes += 1
                props = catalog[call["name"]]["parameters"].get("properties", {})
                refs = [
                    v
                    for k, v in call.get("arguments", {}).items()
                    if props.get(k, {}).get("x-ref") and isinstance(v, str) and v
                ]
                if (
                    refs
                    and all(value in visible for value in refs)
                    and any(kind(c, catalog) == "read" for c in calls[:index])
                ):
                    reads_with_known_refs += 1
    return {
        "samples": len(rows),
        "ask_positions_zero_based_index_over_call_count": dict(positions),
        "ask_companion_call_kinds": dict(companions),
        "writes": writes,
        "writes_with_ref_text_already_visible_and_prior_read": reads_with_known_refs,
        "reference_measure_note": "substring presence in whitelisted input; heuristic, not proof a read is unnecessary",
    }


def baseline_predictions(rows, runtime, root, mode):
    predictions = []
    for row in rows:
        env = runtime.ToolEnv("train", row["id"], root=root)
        if mode == "gold-replay":
            for call in row["label"]["tool_calls"]:
                env.call(call["name"], call.get("arguments", {}))
        predictions.append(
            {
                "id": row["id"],
                "tool_calls": env.get_tool_calls(),
                "state_hash": env.get_state_hash(),
            }
        )
    return predictions


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True)
    p.add_argument("--manifest", required=True)
    p.add_argument(
        "--partition", choices=["train", "dev", "dev-A", "dev-B"], default="dev-A"
    )
    p.add_argument("--runs", nargs="*", default=[])
    p.add_argument("--baseline", choices=["do-nothing", "gold-replay"])
    p.add_argument("--run-id")
    p.add_argument("--state", default="outputs/autopilot-state.json")
    p.add_argument("--original-manifest", default="outputs/splits.json")
    p.add_argument("--train-policy", action="store_true")
    p.add_argument("--output", required=True)
    args = p.parse_args()
    if bool(args.runs) == bool(args.baseline):
        p.error("Choose either --runs or --baseline")
    output = Path(args.output)
    if output.exists() or output.with_suffix(".details.json").exists():
        raise ValueError("Diagnostic output exists; choose a fresh filename")
    root = Path(args.root)
    if args.baseline and args.partition == "dev-B":
        if not args.run_id:
            p.error("dev-B audits require --run-id and a reserved budget")
        fingerprint = hashlib.sha256(
            Path(args.manifest).read_bytes() + args.baseline.encode()
        ).hexdigest()
        reserve_run(args.state, args.run_id, args.partition, args.baseline, fingerprint)
    rows = select_rows(root, "train", args.manifest, args.partition)
    catalog = tools_from_catalog(root, "train")
    training = select_rows(root, "train", args.original_manifest, "train")
    rare, rare_meta = rare_ids(rows, training)
    report = {
        "kind": "TRAIN PROXY development diagnosis; taxonomy is heuristic, not causal truth",
        "partition": args.partition,
        "rare_subset": rare_meta,
        "runs": [],
    }
    detail_runs = []
    metric_runs = []
    if args.baseline:
        prefix = output.with_suffix("")
        files = [
            Path(str(prefix) + suffix)
            for suffix in (".jsonl", ".metrics.json", ".run.json")
        ]
        if any(f.exists() for f in files):
            raise ValueError("Baseline artifacts exist; refusing overwrite")
        runtime = load_runtime(root, "train")
        predictions = baseline_predictions(rows, runtime, root, args.baseline)
        metrics = evaluate_train(rows, predictions, catalog, runtime, root)
        output.parent.mkdir(parents=True, exist_ok=True)
        files[0].write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in predictions)
        )
        atomic_json(files[1], metrics)
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
        atomic_json(
            files[2],
            {
                "mode": args.baseline,
                "config": vars(args),
                "commit": commit,
                "source_sha256": {
                    p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in [Path(__file__), *Path("src/lifemate").glob("*.py")]
                },
                "dataset_sha256": hashlib.sha256(
                    (root / "train/train.jsonl").read_bytes()
                ).hexdigest(),
                "selection_sha256": hashlib.sha256(
                    "\n".join(r["id"] for r in rows).encode()
                ).hexdigest(),
                "models": [],
                "samples": len(rows),
                "timing_scope": "audit-no-model",
            },
        )
        summary, details = summarize_run(rows, predictions, [], metrics, catalog, rare)
        report["runs"].append({"run": args.baseline, "mode": args.baseline, **summary})
        detail_runs.append({"run": args.baseline, "details": details})
    else:
        for path in args.runs:
            metrics = json.loads(Path(path).read_text())
            prefix = path.removesuffix(".metrics.json")
            predictions = read_jsonl(prefix + ".jsonl")
            traces = (
                read_jsonl(prefix + ".traces.jsonl")
                if Path(prefix + ".traces.jsonl").exists()
                else []
            )
            summary, details = summarize_run(
                rows, predictions, traces, metrics, catalog, rare
            )
            metadata_path = Path(prefix + ".run.json")
            mode = (
                json.loads(metadata_path.read_text()).get("mode", "unknown")
                if metadata_path.exists()
                else "unknown"
            )
            report["runs"].append({"run": Path(prefix).name, "mode": mode, **summary})
            detail_runs.append({"run": Path(prefix).name, "details": details})
            metric_runs.append(metrics)
        if len(metric_runs) == 2:
            report["paired"] = paired_bootstrap(*metric_runs)
    if args.train_policy:
        report["train_policy"] = train_policy(training, catalog)
    if args.partition != "dev-B":
        atomic_json(output.with_suffix(".details.json"), {"runs": detail_runs})
    atomic_json(output, report)
    for row in report["runs"]:
        print(
            json.dumps(
                {
                    k: row[k]
                    for k in (
                        "run",
                        "samples",
                        "score",
                        "state_match_rate",
                        "timeouts",
                        "p95_seconds",
                        "heuristic_taxonomy",
                    )
                },
                ensure_ascii=False,
            )
        )
    if "paired" in report:
        print(json.dumps({"paired": report["paired"]}))
    print(
        json.dumps({"report": str(output), "details_local": args.partition != "dev-B"})
    )


if __name__ == "__main__":
    main()
