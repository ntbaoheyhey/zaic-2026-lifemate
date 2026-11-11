"""Locally replay I12 training samples; keep eligibility separate from inclusion."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from v208_rejection import trial_seed, validate_config

from lifemate.data import load_runtime, make_input, read_jsonl, tools_from_catalog
from lifemate.evaluate import score_calls
from lifemate.run_io import atomic_json


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def audit(row, prediction, trace, trial, *, catalog, env_factory, initial_hash):
    """No prediction or state from a held-out/test sample is accepted here."""
    source = row["id"]
    report = {"id": source, "trial": trial, "accepted": False, "reasons": []}
    reasons = report["reasons"]
    try:
        canonical(prediction)
        canonical(trace)
        if prediction["id"] != source or trace["id"] != source:
            raise ValueError("Source identity differs")
        if (
            trace["sampling_trial"] != trial
            or trace["sampling_seed"] != trial_seed(source, trial)
        ):
            raise ValueError("Sampling receipt differs")
        elapsed = trace["elapsed_seconds"]
        if (
            trace.get("timed_out")
            or trace.get("execution_error")
            or trace.get("watchdog_fired")
            or trace["stop_reason"] not in {"final_text", "ask_missing_info"}
            or not isinstance(elapsed, (int, float))
            or not math.isfinite(elapsed)
            or not 0 <= elapsed <= 30
            or trace["watchdog_kind"] != "spawn-process-sigkill"
            or not 0 < trace["watchdog_seconds"] <= 30
        ):
            reasons.append("incomplete_or_failed_attempt")
            return report, None
        calls, events = prediction["tool_calls"], trace["trace"]
        if not isinstance(calls, list) or len(calls) > 10 or not events:
            raise ValueError("Malformed actual call journal")
        executed = [event for event in events if "executed" in event]
        if [event["executed"] for event in executed] != calls:
            raise ValueError("Actual call journal differs from trace")
        asks = [i for i, call in enumerate(calls) if call["name"] == "sys.ask_missing_info"]
        if trace["stop_reason"] == "ask_missing_info":
            if not calls or asks != [len(calls) - 1]:
                raise ValueError("Nonterminal or missing ASK")
        elif asks or not events[-1].get("final_text"):
            raise ValueError("Missing final generation")
        if any(
            event.get("finish_reason") != "stop"
            or any(event.get(key) for key in ("validation_error", "error", "not_executed"))
            for event in events
        ):
            reasons.append("incomplete_or_rejected_generation")
            return report, None
        env = env_factory(source)
        if env.get_tool_calls() or env.get_state_hash() != initial_hash:
            raise ValueError("Local environment is not fresh or pinned")
        expected = copy.deepcopy(env.get_state())
        expected.update(copy.deepcopy(row["label"]["final_state"]))
        installed = {
            name
            for app in row["context"]["installed_apps"].values()
            for name in app["tools"]
        } | {"sys.ask_missing_info"}
        steps = []
        for call, event in zip(calls, executed, strict=True):
            if call["name"] not in installed or call["name"] not in catalog:
                raise ValueError("Unavailable tool")
            validation = env.validate(call["name"], copy.deepcopy(call["arguments"]))
            if validation.get("ok") is not True:
                raise ValueError("Local schema rejection")
            result = env.call(call["name"], copy.deepcopy(call["arguments"]))
            if result.get("ok") is not True or result.get("done") is False:
                reasons.append("local_execution_error")
            if canonical(result) != canonical(event["result"]):
                reasons.append("replayed_observation_mismatch")
            steps.append({"action": copy.deepcopy(call), "result": result})
        full_state_matches = canonical(env.get_state()) == canonical(expected)
        replay_matches = env.get_state_hash() == prediction["state_hash"]
        if not replay_matches or env.get_tool_calls() != calls:
            reasons.append("replayed_journal_or_hash_mismatch")
        if not full_state_matches:
            reasons.append("full_final_state_mismatch")
        gold = row["label"]["tool_calls"]
        writes = lambda sequence: [
            call for call in sequence if catalog[call["name"]].get("kind") != "read"
        ]
        if canonical(writes(calls)) != canonical(writes(gold)):
            reasons.append("requested_writes_mismatch")
        report["score"] = score_calls(calls, gold, catalog, full_state_matches)
        if report["score"] != 1:
            reasons.append("call_score_below_one")
        report.update(
            accepted=not reasons,
            full_state_matches=full_state_matches,
            replay_matches=replay_matches,
            ordered_calls_differ_from_gold=calls != gold,
        )
        trajectory = {
            "id": f"i12-{source}-k{trial}",
            "parent_id": source,
            "item": make_input(row, "train"),
            "steps": steps,
            "sampling_trial": trial,
        }
        return report, trajectory if not reasons else None
    except (KeyError, TypeError, ValueError, IndexError, AttributeError) as error:
        reasons.append("malformed_or_invalid_" + type(error).__name__)
        return report, None


def collect(job, collected, root, output):
    job, collected, root, output = map(Path, (job, collected, root, output))
    if output.exists():
        raise ValueError("Never overwrite an I12 verdict")
    raw_plan = (job / "plan.local.json").read_bytes()
    plan = json.loads(raw_plan)
    provenance = json.loads((collected / "input-provenance.json").read_text())
    if (
        provenance["plan_sha256"] != hashlib.sha256(raw_plan).hexdigest()
        or provenance["file_pins"] != plan["pins"]
        or provenance["adapter_sha256"] != plan["adapter_sha256"]
        or provenance["base_pins"] != plan["base_pins"]
        or provenance["training"] is not False
    ):
        raise ValueError("Remote provenance differs from sealed I12 inputs")
    decoded = {k: base64.b64decode(v) for k, v in plan["files"].items()}
    if set(decoded) != set(plan["pins"]) or any(
        hashlib.sha256(value).hexdigest() != plan["pins"][name]
        for name, value in decoded.items()
    ):
        raise ValueError("Input pins differ")
    config = json.loads(decoded["bundle/config.json"])
    visible = [
        json.loads(line)
        for line in decoded["bundle/evaluation/data/train/train.jsonl"].splitlines()
    ]
    ids = validate_config(config, visible)
    initial_hashes = json.loads(decoded["bundle/evaluation/config.json"])["initial_state_hashes"]
    raw = {row["id"]: row for row in read_jsonl(root / "train/train.jsonl")}
    for row in visible:
        if row != {key: raw[row["id"]][key] for key in row}:
            raise ValueError("Visible training input changed")
    runtime, catalog = load_runtime(root, "train"), tools_from_catalog(root, "train")
    reports, trajectories, seen = [], [], set()
    output.mkdir(parents=True)
    for trial in range(1, 5):
        pred_path = collected / "probe" / f"trial-{trial}.jsonl"
        trace_path = pred_path.with_suffix(".traces.jsonl")
        if not pred_path.exists() or not trace_path.exists():
            continue
        predictions, traces = read_jsonl(pred_path), read_jsonl(trace_path)
        pids, tids = [r["id"] for r in predictions], [r["id"] for r in traces]
        if pids != tids or pids != ids[: len(pids)]:
            raise ValueError("Incomplete or reordered paired journal")
        for pred, trace in zip(predictions, traces, strict=True):
            report, trajectory = audit(
                raw[pred["id"]], pred, trace, trial,
                catalog=catalog,
                env_factory=lambda sid: runtime.ToolEnv("train", sid, root=root),
                initial_hash=initial_hashes[pred["id"]],
            )
            reports.append(report)
            if trajectory is not None:
                key = canonical([trajectory["parent_id"], trajectory["steps"]])
                report["duplicate_accepted_trajectory"] = key in seen
                if key not in seen:
                    seen.add(key)
                    trajectories.append(trajectory)
    sources = {r["id"] for r in reports if r["accepted"]}
    audit_ids = sorted(
        (row["id"] for row in trajectories),
        key=lambda sid: hashlib.sha256(("v208-i12-audit:" + sid).encode()).hexdigest(),
    )[:20]
    report = {
        "status": "AWAIT_MANUAL_AUDIT" if len(sources) >= 30 else "FAIL_SOURCE_YIELD",
        "attempted": len(reports), "registered_rollouts": 400,
        "accepted_rollouts": sum(r["accepted"] for r in reports),
        "distinct_accepted_sources": len(sources),
        "unique_accepted_trajectories": len(trajectories),
        "accepted_different_call_order_or_arguments": sum(
            r.get("ordered_calls_differ_from_gold", False) and r["accepted"] for r in reports
        ),
        "reasons": dict(Counter(reason for r in reports for reason in r["reasons"])),
        "training_eligible": False, "promotion": False,
        "manual_audit_required": "At least18/20 before inclusion; exclude any known bad rows",
    }
    atomic_json(output / "attempts.json", reports)
    atomic_json(output / "audit-ids.json", audit_ids)
    with (output / "candidate-trajectories.jsonl").open("x") as stream:
        for row in trajectories:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    atomic_json(output / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("job", "collected", "root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(collect(args.job, args.collected, args.root, args.output)))


if __name__ == "__main__":
    main()
