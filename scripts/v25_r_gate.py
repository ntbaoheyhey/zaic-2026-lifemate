"""Combine disjoint R pool scores before authorizing any rewarded training pack."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path

from v22_data import validate_sources
from v22_training import sha
from v25_r_score import select_task, summarize
from v25_sampling import rollout_seed

from lifemate.run_io import atomic_json


def load(path):
    return json.loads(Path(path).read_text())


def verify_pool(tasks, scores):
    receipt = load(tasks / "receipt.json")
    manifest = load(tasks / "bundle/manifest.json")
    report = load(scores / "report.json")
    outcomes = load(scores / "outcomes.json")
    selections = load(scores / "selections.json")
    if (
        report["pool"] not in {"train", "synth"}
        or report["pool"] != receipt["kind"]
        or report["pool"] != manifest["kind"]
        or report["score_on"] != "Mac CPU"
        or report["task_manifest_sha256"] != receipt["manifest_sha256"]
        or sha(tasks / "bundle/manifest.json") != receipt["manifest_sha256"]
        or report["local_scoring_sha256"] != receipt["scoring_sha256"]
        or sha(tasks / "scoring.local.jsonl") != receipt["scoring_sha256"]
    ):
        raise ValueError("Require scored train or invented tasks with unchanged pins")
    rows = manifest["tasks"]
    ids = [row["id"] for row in rows]
    if (
        ids != manifest["ids"]
        or len(ids) != len(set(ids))
        or set(outcomes) - set(ids)
        or any(row["pool"] != report["pool"] for row in rows)
    ):
        raise ValueError("R task identity or pool changed")
    validate_sources(
        [{"id": r["id"], "parent_id": r["source_id"]} for r in rows],
        [],
        final_all_data=True,
    )
    for name, pin in report["artifacts_sha256"].items():
        if sha(name) != pin:
            raise ValueError("Scored trajectory artifact changed")
    for sid, group in outcomes.items():
        if set(group) - {"0", "1", "2", "3"}:
            raise ValueError("Unexpected rollout index")
        for index, value in group.items():
            reward = value["reward"]
            if (
                type(reward) not in (int, float)
                or not math.isfinite(reward)
                or not 0 <= reward <= 1
            ):
                raise ValueError(
                    "Every observed reward must be finite and between zero and one"
                )
            if value["seed"] != rollout_seed(sid, int(index)):
                raise ValueError("Rollout seed differs from the scored task")
            if any(
                type(value[key]) is not int or value[key] < 0
                for key in ("trajectory_bytes", "calls")
            ):
                raise ValueError("Trajectory length must be a nonnegative integer")
    derived = [select_task(row, outcomes.get(row["id"], {})) for row in rows]
    if selections != derived or report["summary"] != summarize(rows, outcomes):
        raise ValueError("R selections or summary do not match measured rewards")
    return {
        "pool": report["pool"],
        "tasks": rows,
        "outcomes": outcomes,
        "selections": derived,
        "report": report,
        "pins": {
            "tasks": {
                n: sha(tasks / n)
                for n in ("receipt.json", "bundle/manifest.json", "scoring.local.jsonl")
            },
            "scores": {
                n: sha(scores / n)
                for n in ("report.json", "outcomes.json", "selections.json")
            },
        },
    }


def combine(pools):
    if len(pools) != 2 or {p["pool"] for p in pools} != {"train", "synth"}:
        raise ValueError("The R gate requires both disjoint train and synthetic pools")
    tasks, outcomes, selections, sources = [], {}, [], set()
    for pool in pools:
        ids = {row["id"] for row in pool["tasks"]}
        ancestry = {row["source_id"] for row in pool["tasks"]}
        if ids.intersection(r["id"] for r in tasks) or ancestry & sources:
            raise ValueError("R pools overlap; do not count a task or source twice")
        sources.update(ancestry)
        tasks.extend(pool["tasks"])
        outcomes.update(pool["outcomes"])
        selections.extend(pool["selections"])
    summary = summarize(tasks, outcomes)
    passed = summary["fixable"] >= 300
    selected = [r for r in selections if r["status"] in {"fixable", "all_fail"}]
    errors = Counter()
    for pool in pools:
        errors.update(pool["report"]["greedy_error_types"])
    report = {
        "metric": "R_fixable_gate",
        "verdict": "pass" if passed else "fail",
        "threshold_tasks": 300,
        "summary": summary,
        "pools": {p["pool"]: p["report"]["summary"] for p in pools},
        "groups": {p["pool"]: p["report"]["groups"] for p in pools},
        "greedy_error_types": dict(errors),
        "input_pins": {p["pool"]: p["pins"] for p in pools},
        "training_authorized": passed,
        "weighted_rft_rows": sum(r["repeats"] for r in selected) if passed else 0,
        "mix": "1:1 weighted RFT rows with the parent's normal F5syn recipe",
        "scope": "Measured tasks only; missing rollouts are not failures. No training pack or GPU launch is created by this report.",
    }
    return report, selected if passed else []


def markdown(report):
    def value(number):
        return "unmeasured" if number is None else f"{number:.3f}"

    lines = [
        "# Lane D environment-reward sampling",
        "",
        f"The 300-fixable-task gate is **{report['verdict'].upper()}**.",
        "",
        "| Pool | Complete / expected | Greedy score | Fixable | Fixable share | All fail | All-fail share | Unobserved |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    groups = {"combined": report["summary"], **report["pools"]}
    for pool, values in report["groups"].items():
        groups.update({pool + ":" + k: v for k, v in values.items()})
    for name, row in groups.items():
        lines.append(
            f"| {name} | {row['complete_tasks']} / {row['expected_tasks']} | "
            f"{value(row['greedy_score'])} | {row['fixable']} | {value(row['fixable_share'])} | "
            f"{row['all_fail']} | {value(row['all_fail_share'])} | {row['unobserved']} |"
        )
    lines.extend(["", "Greedy error categories:", ""])
    lines.extend(f"- {k}: {v}" for k, v in sorted(report["greedy_error_types"].items()))
    lines.extend(
        [
            "",
            f"Distinct fixable sources: {report['summary']['fixable_sources']}.",
            "Fixable selections use the shortest rewarded sampled trajectory three times; all-fail selections use gold twice. Greedy-solved and incomplete tasks are excluded.",
            "No training pack exists until it is rendered, leak-checked and submitted to C for review.",
            "",
        ]
    )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-tasks", type=Path, required=True)
    parser.add_argument("--train-scores", type=Path, required=True)
    parser.add_argument("--synth-tasks", type=Path, required=True)
    parser.add_argument("--synth-scores", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Preserve every existing R gate report")
    pools = [
        verify_pool(args.train_tasks, args.train_scores),
        verify_pool(args.synth_tasks, args.synth_scores),
    ]
    report, selections = combine(pools)
    args.output.mkdir(parents=True)
    atomic_json(args.output / "report.json", report)
    atomic_json(args.output / "selections.json", selections)
    (args.output / "rollouts.md").write_text(markdown(report))
    print(
        json.dumps({k: report[k] for k in ("verdict", "summary", "weighted_rft_rows")})
    )


if __name__ == "__main__":
    main()
