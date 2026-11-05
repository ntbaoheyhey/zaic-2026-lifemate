"""Locally score and replay private CUDA R3 outputs; never infer a Mac/T4 delta."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from prepare_cuda_latency import sanitize
from r11_curate_rationalization import row_digest
from r11_expansion_protocol import TaskToolHint, task_records, training_ids
from r11_rationalize import digest

from lifemate.data import load_runtime, make_input, read_jsonl, tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.run_io import atomic_json, timestamp


def verify_result(manifest, tasks, run, records, bundle_sha, rollout_sha, pip_log=""):
    if (
        run.get("status") != "complete"
        or run.get("job") != manifest["job"]
        or run.get("bundle_sha256") != bundle_sha
        or run.get("rollouts_sha256") != rollout_sha
        or run.get("tasks") != len(tasks)
        or run.get("completed_tasks") != len(tasks)
        or run.get("model") != manifest["model"]
        or run.get("sampling") != manifest["sampling"]
        or run.get("runtime_profile") != manifest.get("runtime_profile")
        or run.get("timeout") != 30
        or len(run.get("gpu", [])) != 2
        or any("T4" not in name for name in run["gpu"])
    ):
        raise ValueError("Incomplete or mismatched CUDA generation result")
    supplements = {}
    for requirement in manifest["requirements"]:
        name, expected = requirement.split("==")
        # Immutable first smoke omitted Hub runtime metadata. Require its exact
        # successful pip-install log; never invent a measured runtime version.
        if (
            name == "huggingface-hub"
            and name not in run["runtime"]
            and manifest.get("part") == "smoke"
        ):
            version = re.escape(expected)
            satisfied = re.search(
                r"(?m)^Requirement already satisfied: huggingface-hub=="
                + version
                + r" in [^\n]+\("
                + version
                + r"\)",
                pip_log,
            )
            installed = re.search(
                r"(?m)^Successfully installed [^\n]*huggingface[-_]hub-"
                + version
                + r"(?=\s|$)",
                pip_log,
            )
            if not (satisfied or installed):
                raise ValueError(
                    "Missing Hub runtime needs exact successful pip evidence"
                )
            supplements[name] = {
                "version": expected,
                "evidence": "successful pinned pip install log; not runtime version metadata",
            }
            continue
        if run["runtime"].get(name, "").split("+")[0] != expected:
            raise ValueError("CUDA generation pip differs from frozen requirements")
    keys = [(r["id"], r["trial"], r["seed"]) for r in records]
    wanted = [(t["source_id"], t["trial"], t["seed"]) for t in tasks]
    if keys != wanted or len(set(keys)) != len(keys):
        raise ValueError("Missing, reordered, duplicate or changed generation tasks")
    return supplements


def replay_record(record, raw, runtime, root):
    """Verify actual observations for every rollout, including rejected ones."""
    if set(record) != {"id", "trial", "seed", "prediction", "trace"}:
        raise ValueError("Unexpected remote rollout fields")
    prediction = record["prediction"]
    steps = [
        {"action": event["executed"], "result": event["result"]}
        for event in record["trace"]["trace"]
        if isinstance(event.get("executed"), dict)
    ]
    if [s["action"] for s in steps] != prediction["tool_calls"]:
        raise ValueError("Trace differs from actual predicted calls")
    env = runtime.ToolEnv("train", raw["id"], root=root)
    for step in steps:
        call = step["action"]
        if env.call(call["name"], call.get("arguments", {})) != step["result"]:
            raise ValueError("Remote observation differs from local replay")
    if (
        env.get_tool_calls() != prediction["tool_calls"]
        or env.get_state_hash() != prediction["state_hash"]
    ):
        raise ValueError("Remote call log or state hash differs from local replay")
    return {
        "id": f"{raw['id']}:r3:{record['trial']}",
        "source_id": raw["id"],
        "item": make_input(raw, "train"),
        "steps": steps,
        "replay_hash": prediction["state_hash"],
    }


def collect(job_dir, result_dir, output, root):
    if output.exists() or any(
        p.is_absolute() for p in (job_dir, result_dir, output, root)
    ):
        raise ValueError("Require relative inputs and a fresh output")
    manifest_path = job_dir / "generation.json"
    task_path = job_dir / "tasks.jsonl"
    manifest = json.loads(manifest_path.read_text())
    if digest(task_path) != manifest["files_sha256"]["tasks.jsonl"]:
        raise ValueError("Staged tasks differ from generation manifest")
    tasks = read_jsonl(task_path)
    run_path, rollout_path = result_dir / "run.json", result_dir / "rollouts.jsonl"
    run = json.loads(run_path.read_text())
    records = [
        json.loads(line) for line in rollout_path.read_text().splitlines() if line
    ]
    install_path = result_dir.parent / "install.log"
    supplements = verify_result(
        manifest,
        tasks,
        run,
        records,
        digest(manifest_path),
        digest(rollout_path),
        install_path.read_text() if install_path.exists() else "",
    )
    partitions = [
        Path(p)
        for p in (
            "outputs/splits.json",
            "outputs/p4-training-partition-01/manifest.json",
            "outputs/v8-r-agent-heldout-150-01/manifest.json",
        )
    ]
    original, prepared, heldout = [json.loads(p.read_text()) for p in partitions]
    allowed = set(training_ids(original, prepared, heldout))
    if (
        not set(manifest["ids"]) <= allowed
        or digest(root / "train/train.jsonl") != original["dataset_sha256"]
    ):
        raise ValueError("Frozen TRAIN boundary or data changed")
    raw = {
        r["id"]: r
        for r in read_jsonl(root / "train/train.jsonl")
        if r["id"] in manifest["ids"]
    }
    runtime = load_runtime(root, "train")
    catalog = tools_from_catalog(root, "train")
    if tasks != task_records(list(raw.values()), manifest["ids"], catalog):
        raise ValueError(
            "Tasks differ from exactly four original TRAIN hints per source"
        )
    for task in tasks:
        TaskToolHint(task, catalog)
        if task["sample"] != sanitize(raw[task["source_id"]]):
            raise ValueError("Uploaded task differs from local sanitized TRAIN row")
    scored, accepted, details, seen = [], [], [], set()
    for record in records:
        sid = record["id"]
        trajectory = replay_record(record, raw[sid], runtime, root)
        metrics = evaluate_train(
            [raw[sid]],
            [{"id": sid, **record["prediction"]}],
            catalog,
            runtime,
            root,
            traces={sid: record["trace"]},
        )["details"][0]
        scored.append({**record, "metrics": metrics})
        key = sid, json.dumps(record["prediction"]["tool_calls"], sort_keys=True)
        if (
            metrics["score_with_recorded_timeouts"] == 1
            and metrics["hash_valid"]
            and not metrics["schema_rejections"]
            and key not in seen
        ):
            seen.add(key)
            exact = (
                record["prediction"]["tool_calls"] == raw[sid]["label"]["tool_calls"]
            )
            accepted.append(trajectory)
            details.append(
                {
                    "id": trajectory["id"],
                    "exact_gold_calls": exact,
                    "row_sha256": row_digest(trajectory),
                }
            )
    output.mkdir(parents=True)
    for name, rows in (
        ("scored-rollouts.jsonl", scored),
        ("stripped-trajectories.jsonl", accepted),
    ):
        with (output / name).open("x") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    report = {
        "time": timestamp(),
        "job": manifest["job"],
        "sources": len(raw),
        "tasks": len(records),
        "full_success_rollouts": sum(
            r["metrics"]["score_with_recorded_timeouts"] == 1
            and not r["metrics"]["schema_rejections"]
            for r in scored
        ),
        "timeouts": sum(r["metrics"]["timed_out"] for r in scored),
        "execution_errors": sum(r["metrics"]["execution_error"] for r in scored),
        "actual_calls": sum(len(r["prediction"]["tool_calls"]) for r in records),
        "kept_unique_trajectories": len(accepted),
        "non_gold_needing_semantic_review": sum(
            not d["exact_gold_calls"] for d in details
        ),
        "input_and_observation_replay_verified": True,
        "pip_evidence_supplement": supplements,
        "details": details,
        "input_sha256": {
            str(p): digest(p)
            for p in [
                manifest_path,
                task_path,
                run_path,
                rollout_path,
                *partitions,
                *([install_path] if supplements else []),
            ]
        },
        "files_sha256": {
            str(output / name): digest(output / name)
            for name in ("scored-rollouts.jsonl", "stripped-trajectories.jsonl")
        },
        "scope": "CUDA TRAIN data yield only; no CUDA greedy control, no Mac/T4 paired gain; non-gold targets require pinned semantic review before SFT",
    }
    atomic_json(output / "report.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-dir", type=Path, required=True)
    parser.add_argument("--result-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=Path("data"))
    args = parser.parse_args()
    report = collect(args.job_dir, args.result_dir, args.output, args.root)
    print(
        json.dumps(
            {
                k: report[k]
                for k in (
                    "tasks",
                    "full_success_rollouts",
                    "timeouts",
                    "kept_unique_trajectories",
                )
            }
        )
    )
