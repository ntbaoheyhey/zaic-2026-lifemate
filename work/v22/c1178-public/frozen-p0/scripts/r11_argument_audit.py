"""R2 offline argument-source audit. Labels are diagnostics, never runtime inputs."""

from __future__ import annotations

import argparse
import collections
import json
import re
import unicodedata
from pathlib import Path

from lifemate.data import load_runtime, make_input, read_jsonl, tools_from_catalog
from lifemate.evaluate import call_matches, token_f1
from lifemate.run_io import atomic_json, timestamp


def leaves(value, path=()):
    if isinstance(value, dict):
        for key, child in value.items():
            if key in {"label", "final_state", "_meta"}:
                continue
            yield from leaves(child, (*path, key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from leaves(child, (*path, index))
    else:
        yield path, value


def normalized(value):
    return " ".join(unicodedata.normalize("NFC", str(value)).casefold().split())


def sources(value, evidence):
    if value is None or isinstance(value, bool) or normalized(value) == "":
        return []
    needle = normalized(value)
    found = set()
    for origin, source in evidence:
        for _, candidate in leaves(source):
            if candidate is None or isinstance(candidate, bool):
                continue
            haystack = normalized(candidate)
            if needle == haystack or (
                origin == "input"
                and re.search(r"(?<!\w)" + re.escape(needle) + r"(?!\w)", haystack)
            ):
                found.add(origin)
    return sorted(found)


def align(predicted, gold):
    """Minimum differing-leaf assignment per name, without double-using a gold call."""
    from scipy.optimize import linear_sum_assignment

    aligned = {}
    for name in sorted({c["name"] for c in predicted}):
        pi = [i for i, c in enumerate(predicted) if c["name"] == name]
        gi = [i for i, c in enumerate(gold) if c["name"] == name]
        if not gi:
            continue
        cost = []
        for p in pi:
            a = dict(leaves(predicted[p].get("arguments", {})))
            row = []
            for g in gi:
                b = dict(leaves(gold[g].get("arguments", {})))
                row.append(sum(a.get(k) != b.get(k) for k in a.keys() | b.keys()))
            cost.append(row)
        left, right = linear_sum_assignment(cost)
        aligned.update({pi[p]: gi[g] for p, g in zip(left, right)})
    return aligned


def audit_sample(row, label, trace, initial, catalog):
    predicted, gold = label["predicted_calls"], label["gold_calls"]
    events = [e for e in trace["trace"] if isinstance(e.get("executed"), dict)]
    if [e["executed"] for e in events] != predicted:
        raise ValueError("Trace executed calls differ from actual prediction log")
    evidence = [("input", make_input(row, "train")), ("initial_environment", initial)]
    aligned = align(predicted, gold)
    mismatches = []
    for index, (call, event) in enumerate(zip(predicted, events)):
        if index in aligned:
            target = gold[aligned[index]]
            if not call_matches(call, target, catalog):
                a, b = (
                    dict(leaves(call.get("arguments", {}))),
                    dict(leaves(target.get("arguments", {}))),
                )
                properties = (
                    catalog[call["name"]].get("parameters", {}).get("properties", {})
                )
                for key in sorted(a.keys() | b.keys(), key=str):
                    spec = properties.get(key[0], {})
                    if key in a and key in b:
                        exact = json.dumps(a[key], sort_keys=True) == json.dumps(
                            b[key], sort_keys=True
                        )
                        fuzzy_match = (
                            len(key) == 1
                            and spec.get("x-match") == "fuzzy"
                            and token_f1(a[key], b[key]) > 0.6
                        )
                        if exact or fuzzy_match:
                            continue
                    is_id = (
                        bool(spec.get("x-ref"))
                        or str(key[-1]).endswith("_id")
                        or key[-1] == "id"
                    )
                    origins = sources(b.get(key), evidence) if key in b else []
                    pred_origins = sources(a.get(key), evidence) if key in a else []
                    if key not in b:
                        kind = "extra_argument"
                    elif "enum" in spec or isinstance(b[key], bool):
                        kind = "enum_or_boolean_choice"
                    elif origins:
                        kind = "available_value_mismatch"
                    else:
                        kind = "inference_or_unobserved_value"
                    mismatches.append(
                        {
                            "call_index": index,
                            "gold_index": aligned[index],
                            "name": call["name"],
                            "argument_path": list(key),
                            "predicted": a.get(key),
                            "gold": b.get(key),
                            "predicted_present": key in a,
                            "gold_present": key in b,
                            "is_id": is_id,
                            "gold_sources_before_call": origins,
                            "predicted_sources_before_call": pred_origins,
                            "kind": kind,
                            "unsupported_id_retry_candidate": bool(
                                is_id
                                and key in a
                                and a[key] is not None
                                and not pred_origins
                            ),
                        }
                    )
        # Future results and gold observations must never ground an earlier call.
        evidence.append(("prior_observation", event.get("result", {})))
    kinds = collections.Counter(d["kind"] for d in mismatches)
    return {
        "id": row["id"],
        "category": label["category"],
        "mismatches": mismatches,
        "kinds": dict(kinds),
        "any_available_mismatch": bool(kinds["available_value_mismatch"]),
        "available_only": bool(mismatches)
        and set(kinds) == {"available_value_mismatch"},
        "any_unsupported_id": any(
            d["unsupported_id_retry_candidate"] for d in mismatches
        ),
    }


def run(root, diagnosis_path, output):
    diagnosis = json.loads(Path(diagnosis_path).read_text())
    allowed_part = diagnosis["partition"]
    if allowed_part not in {"dev-A", "train-heldout"}:
        raise ValueError("R2 supports only train-heldout150 and dev-A")
    manifest = (
        "outputs/dev-ab.json"
        if allowed_part == "dev-A"
        else "outputs/v8-r-agent-heldout-150-01/manifest.json"
    )
    ids_meta = json.loads(Path(manifest).read_text())
    ids = set(
        ids_meta["partitions"]["dev-A"] if allowed_part == "dev-A" else ids_meta["ids"]
    )
    labels = read_jsonl(diagnosis["labels"])
    if {r["id"] for r in labels} != ids:
        raise ValueError("Diagnosis does not match frozen partition")
    rows = {
        r["id"]: r for r in read_jsonl(root / "train/train.jsonl") if r["id"] in ids
    }
    path = Path(diagnosis["predictions"])
    traces = {r["id"]: r for r in read_jsonl(path.with_suffix(".traces.jsonl"))}
    catalog = tools_from_catalog(root, "train")
    predictions = {r["id"]: r for r in read_jsonl(path)}
    runtime = load_runtime(root, "train")
    reconstructed = []
    for label in labels:
        sid = label["id"]
        if label["category"] != "wrong_argument" or traces[sid]["trace"]:
            continue
        env = runtime.ToolEnv("train", sid, root=root)
        events = []
        for call in predictions[sid]["tool_calls"]:
            result = env.call(call["name"], call.get("arguments", {}))
            events.append({"executed": call, "result": result})
        if (
            env.get_tool_calls() != predictions[sid]["tool_calls"]
            or env.get_state_hash() != predictions[sid]["state_hash"]
        ):
            raise ValueError("Actual-call replay does not reproduce recorded hash")
        traces[sid] = {**traces[sid], "trace": events}
        reconstructed.append(sid)
    details = [
        audit_sample(
            rows[label["id"]],
            label,
            traces[label["id"]],
            json.loads(
                (
                    root / "train/train_environment" / label["id"] / "state.json"
                ).read_text()
            ),
            catalog,
        )
        for label in labels
        if label["category"] == "wrong_argument"
    ]
    counts = collections.Counter(d["kind"] for r in details for d in r["mismatches"])
    total = sum(counts.values())
    summary = {
        "partition": allowed_part,
        "control_predictions": str(path),
        "wrong_argument_samples": len(details),
        "observation_replays_hash_verified": len(reconstructed),
        "mismatch_fields": total,
        "field_kinds": dict(counts),
        "available_value_field_fraction": counts["available_value_mismatch"]
        / max(total, 1),
        "samples_with_any_available_mismatch": sum(
            r["any_available_mismatch"] for r in details
        ),
        "samples_with_available_mismatches_only": sum(
            r["available_only"] for r in details
        ),
        "samples_with_unsupported_id": sum(r["any_unsupported_id"] for r in details),
        "unsupported_id_fields": sum(
            d["unsupported_id_retry_candidate"]
            for r in details
            for d in r["mismatches"]
        ),
        "limits": "Value availability is an upper bound, not proof of intended entity. Same-name minimum-cost alignment; no gold/future results in evidence. Heldout existing predictions are fast E5, not main; main-heldout still needs measurement.",
    }
    atomic_json(output / (allowed_part + "-details.json"), details)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_absolute():
        raise ValueError("Use a fresh relative output directory")
    args.output.mkdir(parents=True)
    report = {
        "run": args.output.name,
        "time": timestamp(),
        "arms": [
            run(args.root, p, args.output)
            for p in [
                "outputs/v10-d/heldout-e5-diagnosis.json",
                "outputs/v10-d/main-gold-diagnosis.json",
            ]
        ],
    }
    atomic_json(args.output / "report.json", report)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
