"""Score the complete paired K-P1 predictions on the local ToolEnv only."""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path

from v20_score_g0 import collect_panel, rollout_metric
from v22_jobs import digest
from v22_measurement import at_budget

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def verdict(panels):
    if any(not panels.get(key, {}).get("complete") for key in ("off", "on")):
        return {"status": "INCOMPLETE", "value": None}
    off, on = panels["off"], panels["on"]
    gain = on["value"] - off["value"]
    empty_delta = on["empty"] - off["empty"]
    return {
        "status": "COMPLETE",
        "value": "pass" if gain >= 3.0 and empty_delta <= 5 else "fail",
        "score_gain": gain,
        "empty_delta": empty_delta,
    }


def score(launch, collected, root, output):
    launch, collected, root, output = map(Path, (launch, collected, root, output))
    if output.exists():
        raise ValueError("Preserve the existing K-P1 verdict")
    plan = json.loads((launch / "plan.local.json").read_text())
    preflight = json.loads((launch / "cpu-preflight.json").read_text())
    if digest((launch / "plan.local.json").read_bytes()) != preflight["plan_sha256"]:
        raise ValueError("Sealed K-P1 plan changed")
    provenance = json.loads((collected / "input-provenance.json").read_text())
    expected = {
        "job": plan["job"],
        "file_pins": plan["pins"],
        "base_pins": plan["base_sha256"],
        "tool_cards": plan["tool_cards"],
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
        "training": False,
        "watchdog_seconds": 50,
    }
    if provenance != expected:
        raise ValueError("Remote K-P1 inference provenance differs from its plan")
    raw = base64.b64decode(plan["files"]["evaluation/manifest.json"], validate=True)
    if digest(raw) != plan["evaluation_manifest_sha256"]:
        raise ValueError("Paired panel identity changed")
    ids = json.loads(raw)["ids"]
    labels = {row["id"]: row for row in read_jsonl(launch / "scoring.local.jsonl")}
    kit = {row["id"]: row for row in read_jsonl(root / "train/train.jsonl")}
    if set(labels) != set(ids) or any(
        labels[sid]["label"] != kit[sid]["label"] for sid in ids
    ):
        raise ValueError("Local scoring labels differ from the original train kit")
    runtime, catalog = load_runtime(root, "train"), tools_from_catalog(root, "train")
    panels, detailed = {}, {}
    for variant in ("off", "on"):
        panel = collect_panel([collected / f"kp1-{variant}.jsonl"], ids)
        measured = rollout_metric(panel, ids, root, labels, catalog, runtime)
        summary = {"complete": measured["complete"], "expected": len(ids)}
        if measured["complete"]:
            summary.update(
                **at_budget(measured, 50),
                empty=sum(
                    not row["tool_calls"] for row in panel["predictions"].values()
                ),
                over_30_seconds=sum(
                    row["elapsed_seconds"] is not None and row["elapsed_seconds"] > 30
                    for row in measured["details"]
                ),
            )
        panels[variant], detailed[variant] = summary, measured
    result = {
        "job": plan["job"],
        "checkpoint": "Qwen3-4B-Instruct-2507-base",
        "panels": panels,
        "gate": verdict(panels),
        "cards_sha256": plan["tool_cards"]["sha256"],
        "plan_sha256": preflight["plan_sha256"],
        "score_on": "Mac CPU",
    }
    output.mkdir(parents=True)
    atomic_json(output / "details.json", detailed)
    atomic_json(output / "report.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("launch", "collected", "root", "output"):
        parser.add_argument("--" + name, required=True)
    print(json.dumps(score(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
