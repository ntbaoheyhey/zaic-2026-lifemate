"""Group-specific counterfactuals and empty-call evidence, local CPU only."""

import argparse
import collections
import itertools
import json
from pathlib import Path

from diagnose_runs import paired_bootstrap
from diagnose_v10 import oracle_args, oracle_names, replay, selected

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def extra_removals(pred, gold):
    positions = collections.defaultdict(list)
    for index, call in enumerate(pred):
        positions[call["name"]].append(index)
    counts = collections.Counter(c["name"] for c in gold)
    choices = [
        list(itertools.combinations(ids, min(len(ids), counts[name])))
        for name, ids in positions.items()
    ]
    for kept_groups in itertools.product(*choices):
        keep = {i for group in kept_groups for i in group}
        yield [c for i, c in enumerate(pred) if i in keep]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--diagnosis", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Keep previous diagnostic outputs immutable")
    diagnosis = json.loads(args.diagnosis.read_text())
    labels = read_jsonl(diagnosis["labels"])
    rows = {r["id"]: r for r in selected(args.root, diagnosis["partition"])}
    catalog, runtime = (
        tools_from_catalog(args.root, "train"),
        load_runtime(args.root, "train"),
    )
    path = Path(diagnosis["predictions"])
    traces = {r["id"]: r for r in read_jsonl(path.with_suffix(".traces.jsonl"))}
    results, empties = [], []
    for label in labels:
        category = label["category"]
        p, g = label["predicted_calls"], label["gold_calls"]
        if category in {"wrong_argument", "wrong_tool", "extra_calls"}:
            candidates = {
                "wrong_argument": [oracle_args(p, g)],
                "wrong_tool": [oracle_names(p, g)],
                "extra_calls": list(extra_removals(p, g)),
            }[category]
            replayed = [
                replay(rows[label["id"]], calls, catalog, runtime, args.root)
                for calls in candidates
            ]
            best = max(replayed, key=lambda r: r["score"])
            results.append(
                {
                    "id": label["id"],
                    "category": category,
                    "control": label["score"],
                    "oracle": best["score"],
                    "candidates": len(candidates),
                    "state_match": best["state_match"],
                }
            )
        if not p:
            trace = traces[label["id"]]
            events = [e for e in trace["trace"] if "model_output" in e]
            empties.append(
                {
                    "id": label["id"],
                    "false_empty": bool(g),
                    "stop_reason": trace["stop_reason"],
                    "timed_out": trace["timed_out"],
                    "turns": len({e["step"] for e in events}),
                    "finish_reasons": sorted(
                        {e.get("finish_reason", "unknown") for e in events}
                    ),
                    "outputs": [e["model_output"] for e in events],
                    "validation_errors": [
                        e["validation_error"]
                        for e in trace["trace"]
                        if "validation_error" in e
                    ],
                }
            )
    control = {r["id"]: r["score"] for r in labels}
    states = {r["id"]: r["state_match"] for r in labels}
    groups = {}
    for category in ("wrong_argument", "wrong_tool", "extra_calls"):
        modified = {
            **control,
            **{r["id"]: r["oracle"] for r in results if r["category"] == category},
        }
        modified_states = {
            **states,
            **{r["id"]: r["state_match"] for r in results if r["category"] == category},
        }
        groups[category] = {
            "group_samples": sum(r["category"] == category for r in results),
            "pair": paired_bootstrap(
                {
                    "details": [
                        {"id": k, "score": v, "state_match": states[k]}
                        for k, v in control.items()
                    ]
                },
                {
                    "details": [
                        {"id": k, "score": v, "state_match": modified_states[k]}
                        for k, v in modified.items()
                    ]
                },
            ),
        }
    atomic_json(
        args.output,
        {
            "source": str(args.diagnosis),
            "groups": groups,
            "interventions": results,
            "zero_calls": empties,
            "caveat": "Group-specific, independent oracle fixes. Extra-call oracle only deletes surplus name occurrences; position-name oracle keeps args/count. Latency excluded.",
        },
    )
    print(json.dumps(groups))


if __name__ == "__main__":
    main()
