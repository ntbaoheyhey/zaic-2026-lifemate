"""Replay one frozen postprocessing factor on validated heldout-agent predictions."""

import argparse
import hashlib
import json
import time
from pathlib import Path

from cuda_latency import digest
from diagnose_runs import paired_bootstrap
from research_postprocess import replay
from score_research_agent_pair import empty_breakdown, score

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.run_io import atomic_json


def measure(args):
    if args.output.exists():
        raise ValueError("Never overwrite replay outputs")
    # Validate both original arms and all fingerprints before any replay.
    score(args.bundle, args.result, args.root)
    rules = json.loads(args.rules.read_text())
    frozen = json.loads((args.bundle / "heldout.json").read_text())
    original = json.loads((args.bundle / "original.json").read_text())
    training = set(original["partitions"]["train"]) - set(frozen["ids"])
    if (
        rules["enabled_by_default"] is not False
        or rules["heldout_manifest_sha256"] != digest(args.bundle / "heldout.json")
        or rules["dataset_sha256"] != frozen["dataset_sha256"]
        or rules["samples"] != len(training)
        or rules["selection_sha256"]
        != hashlib.sha256("\n".join(sorted(training)).encode()).hexdigest()
    ):
        raise ValueError("Rules were not learned exclusively outside heldout")
    all_rows = {r["id"]: r for r in read_jsonl(args.root / "train/train.jsonl")}
    rows = [all_rows[sid] for sid in frozen["ids"]]
    prior = read_jsonl(args.result / (args.arm + ".jsonl"))
    traces = {
        t["id"]: t for t in read_jsonl(args.result / (args.arm + ".traces.jsonl"))
    }
    catalog, runtime = (
        tools_from_catalog(args.root, "train"),
        load_runtime(args.root, "train"),
    )
    control = evaluate_train(rows, prior, catalog, runtime, args.root, traces)
    started = time.monotonic()
    predictions = [
        replay(
            row,
            pred,
            catalog,
            runtime,
            args.root,
            rules,
            repair=args.repair_env_arguments,
            reads=args.insert_trained_reads,
        )
        for row, pred in zip(rows, prior, strict=True)
    ]
    elapsed = time.monotonic() - started
    candidate = evaluate_train(rows, predictions, catalog, runtime, args.root, traces)
    args.output.mkdir(parents=True)
    path = args.output / "predictions.jsonl"
    path.write_text(
        "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in predictions)
    )
    report = {
        "kind": "CPU replay of frozen Kaggle heldout calls, no model inference",
        "partition": "train-heldout-agent",
        "samples": 150,
        "arm": args.arm,
        "flags": {
            "repair_env_arguments": args.repair_env_arguments,
            "insert_trained_reads": args.insert_trained_reads,
        },
        "rules_sha256": digest(args.rules),
        "original_run_sha256": digest(args.result / "run.json"),
        "predictions_sha256": digest(path),
        "scorer_sha256": digest(__file__),
        "changed_call_samples": sum(
            a["tool_calls"] != b["tool_calls"]
            for a, b in zip(prior, predictions, strict=True)
        ),
        "cpu_replay_seconds": elapsed,
        "paired": paired_bootstrap(control, candidate),
        "arms": {},
        "limitations": [
            "Downstream LLM decisions stay frozen despite changed read results",
            "Original timeout/error penalties remain; CPU overhead is not an A30 latency measurement",
            "Live controller validation required before deployment",
        ],
    }
    for name, result in (("control", control), ("postprocessed", candidate)):
        report["arms"][name] = {
            **{
                k: result[k]
                for k in (
                    "score_with_recorded_timeouts",
                    "state_match_rate",
                    "timeouts",
                    "execution_errors",
                )
            },
            **empty_breakdown(result["details"]),
            "call_f1_ignoring_state": sum(
                d["call_f1_ignoring_state"] for d in result["details"]
            )
            / len(rows),
        }
    atomic_json(args.output / "summary.json", report)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--result", type=Path, required=True)
    p.add_argument("--root", type=Path, default=Path("data"))
    p.add_argument(
        "--rules", type=Path, default=Path("research/lifemate/v8-r34-rules.json")
    )
    p.add_argument("--arm", choices=("best-e5", "fewshot0"), default="best-e5")
    p.add_argument("--output", type=Path, required=True)
    factor = p.add_mutually_exclusive_group()
    factor.add_argument("--repair-env-arguments", action="store_true")
    factor.add_argument("--insert-trained-reads", action="store_true")
    print(json.dumps(measure(p.parse_args()), ensure_ascii=False))
