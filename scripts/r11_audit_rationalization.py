"""Audit R3 novelty and hint removal on CPU without changing its frozen yield gate.

Model rescue, distinct call trajectories, and previously unseen training pairs
are different measurements. Replaying gold successfully is not a new target.
"""

from __future__ import annotations

import argparse
import copy
import json
from collections import Counter
from pathlib import Path

from r11_rationalize import digest, summarize

from lifemate.data import load_runtime, make_input, read_jsonl
from lifemate.run_io import atomic_json, timestamp


def signature(item, steps):
    return json.dumps([item, steps], sort_keys=True, ensure_ascii=False)


def read_rollouts(path):
    # Unlike dataset rows, rollout records intentionally repeat each source id.
    # summarize() validates their unique (source id, trial) identities.
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def audit(accepted, records, raw, prior, runtime, root):
    """Fail closed on modified inputs/observations; count exact, not semantic, novelty."""
    ids = sorted({r["id"] for r in records})
    measured = summarize(records, ids)
    indexed = {(r["id"], r["trial"]): r for r in records}
    known = {signature(r["item"], r["steps"]) for r in prior}
    seen, details = set(), []
    for row in accepted:
        if set(row) != {"id", "source_id", "item", "steps", "replay_hash"}:
            raise ValueError("Unstripped trajectory fields")
        sid = row["source_id"]
        trial = int(row["id"].rsplit(":", 1)[-1])
        if (
            sid not in raw
            or trial not in range(1, 5)
            or row["id"] != f"{sid}:r3:{trial}"
        ):
            raise ValueError("Unexpected training source/trial")
        if row["item"] != make_input(raw[sid], "train"):
            raise ValueError("Input differs from original; hint removal unverified")
        record = indexed[sid, trial]
        metrics = record["metrics"]
        if not (
            metrics["score_with_recorded_timeouts"] == 1
            and metrics["hash_valid"]
            and not metrics["schema_rejections"]
        ):
            raise ValueError("Accepted trajectory was not fully successful")
        calls = [s["action"] for s in row["steps"]]
        if calls != record["prediction"]["tool_calls"]:
            raise ValueError("Accepted calls differ from actual model calls")
        key = sid, json.dumps(calls, sort_keys=True)
        if key in seen:
            raise ValueError("Duplicate accepted call trajectory")
        seen.add(key)
        env = runtime.ToolEnv("train", sid, root=root)
        expected = copy.deepcopy(env.get_state())
        expected.update(copy.deepcopy(raw[sid]["label"]["final_state"]))
        for step in row["steps"]:
            if set(step) != {"action", "result"}:
                raise ValueError("Unstripped step fields")
            action = step["action"]
            result = env.call(action["name"], action.get("arguments", {}))
            if result != step["result"]:
                raise ValueError("Observation differs from real ToolEnv replay")
        if (
            env.get_tool_calls() != calls
            or env.get_state_hash() != row["replay_hash"]
            or row["replay_hash"] != record["prediction"]["state_hash"]
            or row["replay_hash"] != runtime.state_hash(expected)
        ):
            raise ValueError("Actual call/hash replay failed")
        greedy = indexed[sid, 0]["metrics"]
        rescued = not (
            greedy["score_with_recorded_timeouts"] == 1
            and greedy["hash_valid"]
            and not greedy["schema_rejections"]
        )
        details.append(
            {
                "id": row["id"],
                "source_id": sid,
                "rescued_greedy_failure": rescued,
                "exact_gold_calls": calls == raw[sid]["label"]["tool_calls"],
                "exact_prior_training_trajectory": signature(row["item"], row["steps"])
                in known,
                "calls": len(calls),
            }
        )
    expected_keys = {
        (r["id"], json.dumps(r["prediction"]["tool_calls"], sort_keys=True))
        for r in records
        if r["trial"] > 0
        and r["metrics"]["score_with_recorded_timeouts"] == 1
        and r["metrics"]["hash_valid"]
        and not r["metrics"]["schema_rejections"]
    }
    if seen != expected_keys:
        raise ValueError("Accepted output omits a successful unique trajectory")
    counts = Counter(
        ("rescued" if r["rescued_greedy_failure"] else "already_correct")
        + ("_gold_calls" if r["exact_gold_calls"] else "_different_calls")
        for r in details
    )
    return {
        "pilot_yield": measured,
        "accepted_unique_trajectories": len(details),
        "accepted_rescued_sources": len(
            {r["source_id"] for r in details if r["rescued_greedy_failure"]}
        ),
        "exact_gold_call_trajectories": sum(r["exact_gold_calls"] for r in details),
        "exact_prior_training_duplicates": sum(
            r["exact_prior_training_trajectory"] for r in details
        ),
        "rescue_by_call_novelty": dict(counts),
        "input_and_observation_replay_verified": True,
        "details": details,
        "scope": "Exact equality audit only, not semantic novelty or heldout gain; frozen R3 expansion gate unchanged",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--prior-report", type=Path, required=True)
    parser.add_argument(
        "--plan", type=Path, default=Path("outputs/v11-r3-pilot-plan-01.json")
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_absolute():
        raise ValueError("Choose a fresh relative output")
    plan = json.loads(args.plan.read_text())
    if digest(args.root / "train/train.jsonl") != plan["dataset_sha256"]:
        raise ValueError("Training data fingerprint changed")
    for name, sha in plan["input_sha256"].items():
        if digest(name) != sha:
            raise ValueError("Frozen partition fingerprint changed")
    source_report = args.source / "report.json"
    report = json.loads(source_report.read_text())
    prior_report = json.loads(args.prior_report.read_text())
    paths = [args.source / n for n in ("rollouts.jsonl", "stripped-trajectories.jsonl")]
    for path, manifest in [*((p, report) for p in paths), (args.prior, prior_report)]:
        if manifest["files_sha256"].get(str(path)) != digest(path):
            raise ValueError("Verified source fingerprint changed")
    records, accepted = read_rollouts(paths[0]), read_jsonl(paths[1])
    if len(accepted) != report["kept_unique_trajectories"]:
        raise ValueError("Accepted count differs from verified report")
    if not {r["id"] for r in records} <= set(plan["ids"]):
        raise ValueError("Rollouts outside frozen train64")
    raw = {
        r["id"]: r
        for r in read_jsonl(args.root / "train/train.jsonl")
        if r["id"] in plan["ids"]
    }
    result = audit(
        accepted,
        records,
        raw,
        read_jsonl(args.prior),
        load_runtime(args.root, "train"),
        args.root,
    )
    if any(report.get(k) != v for k, v in result["pilot_yield"].items()):
        raise ValueError("Yield disagrees with source report")
    result.update(
        created_at=timestamp(),
        input_sha256={
            str(p): digest(p)
            for p in [
                args.plan,
                source_report,
                *paths,
                args.prior,
                args.prior_report,
                Path("scripts/r11_audit_rationalization.py"),
            ]
        },
    )
    atomic_json(args.output, result)
    print(
        json.dumps(
            {
                k: result[k]
                for k in [
                    "accepted_unique_trajectories",
                    "exact_gold_call_trajectories",
                    "exact_prior_training_duplicates",
                ]
            }
        )
    )


if __name__ == "__main__":
    main()
