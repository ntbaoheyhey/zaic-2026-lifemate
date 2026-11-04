"""Score complete paired gold-agent outputs locally, outside model inference."""

import argparse
import json
from collections import Counter
from pathlib import Path

from cuda_latency import digest
from diagnose_runs import paired_bootstrap
from kaggle_inputs import verify_files
from research_agent_pair import ARMS, verify_input

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.run_io import atomic_json


def empty_breakdown(details):
    counts = Counter()
    for d in details:
        empty = d["predicted_calls"] == 0
        required = d["gold_calls"] > 0
        counts.update(
            empty=empty,
            gold_no_call=not required,
            correct_zero_call=empty
            and not required
            and not d.get("timed_out")
            and not d.get("execution_error"),
            false_empty=empty and required,
            false_empty_without_timeout=empty
            and required
            and not d.get("timed_out")
            and not d.get("execution_error"),
            empty_with_timeout=empty and bool(d.get("timed_out")),
            empty_with_execution_error=empty and bool(d.get("execution_error")),
        )
    return dict(counts)


def score(bundle, result, root):
    verify_files(bundle, "research-manifest.json")
    config = verify_input(bundle)
    run = json.loads((result / "run.json").read_text())
    heldout = json.loads((bundle / "heldout.json").read_text())
    ids = heldout["ids"]
    if (
        run["status"] != "complete"
        or run["platform"] != "kaggle"
        or run["partition"] != "train-heldout-agent"
        or run["input_mode"] != "gold"
        or run["smoke"]
        or run["samples"] != 150
        or run["completed_arms"] != list(ARMS)
        or run["gpu"] != ["Tesla T4", "Tesla T4"]
        or run["dtype"] != "torch.float16"
        or run["input_manifest_sha256"] != digest(bundle / "research-manifest.json")
        or run["heldout_sha256"] != digest(bundle / "heldout.json")
        or run["adapter_sha256"] != config["adapter_sha256"]
        or run["runtime_config"] != config["runtime"]
        or digest(root / "train/train.jsonl") != heldout["dataset_sha256"]
    ):
        raise ValueError("Require complete frozen paired heldout150, never smoke")
    expected_artifacts = {
        arm + suffix
        for arm in ARMS
        for suffix in (".jsonl", ".traces.jsonl", ".run.json")
    }
    if set(run["artifacts_sha256"]) != expected_artifacts:
        raise ValueError("Paired artifact inventory differs")
    for name, expected in run["artifacts_sha256"].items():
        if digest(result / name) != expected:
            raise ValueError("Paired output bytes differ")
    rows = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    selected = [rows[sid] for sid in ids]
    runtime = load_runtime(root, "train")
    catalog = tools_from_catalog(root, "train")
    scores, aggregate = {}, {}
    for arm in ARMS:
        predictions = read_jsonl(result / (arm + ".jsonl"))
        traces = read_jsonl(result / (arm + ".traces.jsonl"))
        if [r["id"] for r in predictions] != ids or [r["id"] for r in traces] != ids:
            raise ValueError("Incomplete or reordered heldout outcomes")
        if any(
            t.get("watchdog_seconds") != 30
            or t.get("watchdog_kind") != "spawn-process-sigkill"
            for t in traces
        ):
            raise ValueError("Both arms require the actual 30-second watchdog")
        scores[arm] = evaluate_train(
            selected, predictions, catalog, runtime, root, {t["id"]: t for t in traces}
        )
        s = scores[arm]
        aggregate[arm] = {
            k: s[k]
            for k in (
                "samples",
                "score",
                "score_with_recorded_timeouts",
                "state_match_rate",
                "timeouts",
                "execution_errors",
            )
        }
        aggregate[arm].update(
            **empty_breakdown(s["details"]),
            call_f1_ignoring_state=sum(
                d["call_f1_ignoring_state"] for d in s["details"]
            )
            / len(ids),
            parser_error_samples=sum(
                any("validation_error" in event for event in t.get("trace", []))
                for t in traces
            ),
            schema_rejections=sum(d["schema_rejections"] for d in s["details"]),
            stop_reasons=dict(Counter(t.get("stop_reason") for t in traces)),
        )
    return {
        "partition": "train-heldout-agent",
        "input_mode": "gold",
        "platform": "kaggle",
        "gpu": run["gpu"],
        "dtype": run["dtype"],
        "packages": run["packages"],
        "heldout_ids_sha256": heldout["ids_sha256"],
        "samples": 150,
        "arms": aggregate,
        "fewshot0_vs_e5": paired_bootstrap(scores[ARMS[0]], scores[ARMS[1]]),
        "run_sha256": digest(result / "run.json"),
        "input_manifest_sha256": run["input_manifest_sha256"],
        "scorer_sha256": digest(__file__),
        "limitations": [
            "Train proxy, not official competition score",
            "Gold diagnostic excludes ASR; cannot prove the cause of audio empty regression",
            "Both arms use fast FT; main requires separate heldout validation",
            "Only P evaluates dev-A and changes BEST",
        ],
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--result", type=Path, required=True)
    p.add_argument("--root", type=Path, default=Path("data"))
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    if a.output.exists():
        raise ValueError("Preserve previous scores")
    report = score(a.bundle, a.result, a.root)
    atomic_json(a.output, report)
    print(json.dumps(report, ensure_ascii=False))
