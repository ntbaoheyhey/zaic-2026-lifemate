"""Replay card checkpoints on the Mac, isolating the train and invented runtimes."""

from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

from v20_score_g0 import collect_panel, rollout_metric
from v22_jobs import digest
from v22_measurement import at_budget
from v22_training import fingerprint, sha
from v25_train_evaluate import panel_rows
from v25_train_worker import nonfinite_alarm

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def evaluation_payloads(plan, shared_inputs):
    files = dict(plan["files"])
    for asset in plan.get("external_assets", []):
        name = asset["name"]
        if not name.startswith("v22-assets-evaluation-"):
            continue
        if Path(name).name != name:
            raise ValueError("Invalid evaluation asset name")
        matches = list(Path(shared_inputs).rglob(name))
        if len(matches) != 1 or sha(matches[0]) != asset["sha256"]:
            raise ValueError("Require the pinned evaluation asset")
        entries = json.loads(zlib.decompress(matches[0].read_bytes()))
        if set(entries).intersection(files):
            raise ValueError("Duplicate evaluation files")
        files.update(entries)
    result = {}
    for name, encoded in files.items():
        if not name.startswith(("g1-evaluation/", "synth-hold/")):
            continue
        if ".." in Path(name).parts or "scoring" in name:
            raise ValueError("Only label-free contained evaluation assets may upload")
        raw = base64.b64decode(encoded, validate=True)
        if digest(raw) != plan["pins"][name]:
            raise ValueError("Evaluation file changed")
        result[name] = raw
    required = {
        n for n in plan["pins"] if n.startswith(("g1-evaluation/", "synth-hold/"))
    }
    if set(result) != required:
        raise ValueError("Incomplete evaluation assets")
    return result


def measurement_contract(config):
    return {
        "base_sha256": config["evaluation_spec"]["base_sha256"],
        "asr_sha256": config["evaluation_spec"]["asr_sha256"],
        "evaluation_manifest_sha256": config["evaluation_spec"][
            "evaluation_manifest_sha256"
        ],
        "synth_hold_manifest_sha256": config["synth_hold_manifest_sha256"],
        "h20_ids": config["h20_ids"],
        "controller": config["evaluation_spec"]["controller"],
        "watchdog_seconds": 50,
        "alpha": 1.0,
    }


def kb_verdicts(panels, parent=None, *, nonfinite=False):
    if nonfinite:
        return {"status": "STOP", "reason": "nonfinite-loss", "public_gate": False}
    if parent is None or not parent.get("complete"):
        return {"status": "BASELINE_PENDING", "public_gate": None}
    audio = panels.get("on", {}).get("A152", {})
    if not audio.get("complete"):
        return {"status": "INCOMPLETE", "public_gate": None}
    delta = audio["value"] - parent["value"]
    empty_delta = audio["empty"] - parent["empty"]
    return {
        "status": "STOP" if delta < -20 else "NO_COLLAPSE_ALARM",
        "segment1_alarm": delta < -20,
        "A152_delta": delta,
        "empty_delta": empty_delta,
        "public_gate": delta >= -5 and empty_delta <= 10,
        "scope": "KB alarms and final numeric gate only; C review and file gates remain",
    }


def score_group(config, scoring, predictions, group, output):
    labels = {row["id"]: row for row in read_jsonl(scoring)}
    panels = ["SYNTH_HOLD"] if group == "synth" else ["A152", "H20"]
    result = {"on": {}, "off": {}}
    for panel in panels:
        bundle, rows, _ = panel_rows(config, panel)
        ids = [row["id"] for row in rows]
        if set(ids) - labels.keys():
            raise ValueError("Local scoring labels miss registered sources")
        root = bundle / "data"
        runtime, catalog = (
            load_runtime(root, "train"),
            tools_from_catalog(root, "train"),
        )
        for cards in ("on", "off"):
            collected = collect_panel([predictions / cards / (panel + ".jsonl")], ids)
            measured = rollout_metric(collected, ids, root, labels, catalog, runtime)
            summary = {"complete": measured["complete"], "expected": len(ids)}
            if measured["complete"]:
                summary.update(
                    **at_budget(measured, 50),
                    empty=sum(
                        not r["tool_calls"] for r in collected["predictions"].values()
                    ),
                    over_30_seconds=sum(
                        r["elapsed_seconds"] is not None and r["elapsed_seconds"] > 30
                        for r in measured["details"]
                    ),
                    at_30=at_budget(measured, 30),
                )
            atomic_json(output.parent / f"{cards}-{panel}.details.json", measured)
            result[cards][panel] = summary
    atomic_json(output, result)


def local_panels(plan, preflight, launch, shared_inputs, predictions, output):
    config = dict(plan["config"])
    local = preflight["local_scoring_sha256"]
    for name, pin in local.items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Local label path escapes its root")
        if sha(launch / "scoring-local" / name) != pin:
            raise ValueError("Local scoring labels changed")
    output.mkdir(parents=True)
    measurements = {"on": {}, "off": {}}
    with tempfile.TemporaryDirectory(prefix="lifemate-v25-score-") as directory:
        stage = Path(directory)
        for name, raw in evaluation_payloads(plan, shared_inputs).items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        config.update(
            evaluation_bundle=str(stage / "g1-evaluation"),
            synth_hold_bundle=str(stage / "synth-hold"),
        )
        atomic_json(stage / "config.json", config)
        for group, labels in (
            ("train", "scoring/gold.jsonl"),
            ("synth", "synth-hold/scoring.jsonl"),
        ):
            destination = output / (group + ".json")
            subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "group",
                    "--config",
                    str(stage / "config.json"),
                    "--scoring",
                    str(launch / "scoring-local" / labels),
                    "--predictions",
                    str(predictions),
                    "--group",
                    group,
                    "--output",
                    str(destination),
                ],
                check=True,
            )
            rows = json.loads(destination.read_text())
            for cards, values in measurements.items():
                values.update(rows[cards])
    return measurements


def score(launch, shared_inputs, collected, output, parent_report=None):
    if output.exists():
        raise ValueError("Preserve the existing checkpoint measurement")
    plan = json.loads((launch / "plan.local.json").read_text())
    preflight = json.loads((launch / "cpu-preflight.json").read_text())
    if sha(launch / "plan.local.json") != preflight["plan_sha256"]:
        raise ValueError("Sealed plan changed")
    config = plan["config"]
    work = collected / "fit"
    provenance = json.loads((work / "input-provenance.json").read_text())
    for key, expected in {
        "job": plan["job"],
        "file_pins": plan["pins"],
        "pool_pins": config["pool_pins"],
        "base_pins": config["evaluation_spec"]["base_sha256"],
        "arm": config["arm"],
        "tool_cards": plan["tool_cards"],
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
    }.items():
        if provenance.get(key) != expected:
            raise ValueError("Remote training provenance differs: " + key)
    latest = json.loads((work / "latest.json").read_text())["checkpoint"]
    if Path(latest).name != latest:
        raise ValueError("Invalid checkpoint name")
    checkpoint = work / "checkpoints" / latest
    record = json.loads((checkpoint / "training.json").read_text())
    receipt = json.loads((checkpoint / "resume-receipt.json").read_text())
    for name in ("training.json", "input-provenance.json"):
        if sha(checkpoint / name) != receipt["files_sha256"][name]:
            raise ValueError("Checkpoint metadata changed")
    if (checkpoint / "input-provenance.json").read_bytes() != (
        work / "input-provenance.json"
    ).read_bytes():
        raise ValueError("Checkpoint belongs to another training run")
    if record["state"]["fingerprint"] != fingerprint(
        config["arm"], config["pool_pins"]
    ):
        raise ValueError("Checkpoint arm or pools changed")
    contract = measurement_contract(config)
    parent, parent_data = None, None
    if parent_report is not None:
        parent_data = json.loads(parent_report.read_text())
        if (
            plan.get("parent_checkpoint") is not None
            and parent_data.get("checkpoint") != plan["parent_checkpoint"]
        ):
            raise ValueError("Pilot baseline belongs to a different parent checkpoint")
        if parent_data["measurement_contract"] != contract:
            raise ValueError(
                "Parent panels, ASR or controller differ; measure paired control"
            )
        parent = parent_data["panels"]["off"]["A152"]
    local = preflight["local_scoring_sha256"]
    measurements = local_panels(
        plan, preflight, launch, shared_inputs, work / "predictions" / latest, output
    )
    if config["arm_name"] == "KB":
        verdict = kb_verdicts(measurements, parent, nonfinite=nonfinite_alarm(work))
    elif config["arm_name"] in {"K1", "R1"}:
        if plan.get("segment_kind") == "final":
            pilot_path = Path(preflight["parent_measurement"])
            if sha(pilot_path) != preflight["parent_measurement_sha256"]:
                raise ValueError("The passing continuation pilot measurement changed")
            pilot = json.loads(pilot_path.read_text())
            if (
                pilot["verdict"].get("value") != "pass"
                or pilot["job"] != plan["resume"]["parent_job"]
            ):
                raise ValueError(
                    "Final continuation requires its previously passing pilot"
                )
            verdict = {
                "status": "STOP" if nonfinite_alarm(work) else "FINAL_MEASURED",
                "pilot_passed": True,
                "nonfinite_loss": nonfinite_alarm(work),
                "scope": "Final panels are descriptive; the first checkpoint pilot gate already passed",
            }
        else:
            verdict = k1_verdict(
                measurements,
                None if parent_data is None else parent_data["panels"]["off"],
                complete_sources=record["state"]["sources_seen"]
                == config["checkpoint_source_offset"] + 720,
                nonfinite=nonfinite_alarm(work),
            )
    else:
        raise ValueError("Unregistered card training arm")
    result = {
        "job": plan["job"],
        "checkpoint": latest,
        "arm": config["arm_name"],
        "sources_seen": record["state"]["sources_seen"],
        "complete": all(
            p["complete"] for group in measurements.values() for p in group.values()
        ),
        "panels": measurements,
        "measurement_contract": contract,
        "verdict": verdict,
        "plan_sha256": preflight["plan_sha256"],
        "cards_sha256": plan["tool_cards"]["sha256"]
        if plan.get("tool_cards")
        else None,
        "local_scoring_sha256": local,
        "score_on": "Mac CPU",
        "weights_downloaded": False,
    }
    atomic_json(output / "report.json", result)
    return result


def k1_verdict(panels, parent, *, complete_sources=True, nonfinite=False):
    if nonfinite:
        return {"status": "COMPLETE", "value": "fail", "reason": "nonfinite-loss"}
    if parent is None:
        return {"status": "BASELINE_PENDING", "value": None}
    names = ("A152", "H20", "SYNTH_HOLD")
    if (
        not complete_sources
        or any(not parent.get(p, {}).get("complete") for p in names)
        or any(not panels.get("on", {}).get(p, {}).get("complete") for p in names)
        or not panels.get("off", {}).get("A152", {}).get("complete")
    ):
        return {"status": "INCOMPLETE", "value": None}
    child = panels["on"]
    checks = {
        "audio": child["A152"]["value"] >= parent["A152"]["value"] - 1,
        "empty": child["A152"]["empty"] <= parent["A152"]["empty"] + 2,
        "synth_hold": child["SYNTH_HOLD"]["value"]
        >= max(parent["SYNTH_HOLD"]["value"] - 2, 91.8),
        "cards_off_audio": panels["off"]["A152"]["value"]
        >= parent["A152"]["value"] - 3,
        "no_new_timeouts": all(
            child[p]["timeouts"] <= parent[p]["timeouts"] for p in names
        ),
    }
    return {
        "status": "COMPLETE",
        "value": "pass" if all(checks.values()) else "fail",
        "checks": checks,
    }


def kp2_verdict(panels):
    names = ("A152", "H20", "SYNTH_HOLD")
    if any(
        not panels.get(cards, {}).get(name, {}).get("complete")
        for cards in ("on", "off")
        for name in names
    ):
        return {"status": "INCOMPLETE", "value": None}
    child, parent = panels["on"], panels["off"]
    checks = {
        "audio": child["A152"]["value"] >= parent["A152"]["value"] - 1,
        "synth_hold": child["SYNTH_HOLD"]["value"] >= parent["SYNTH_HOLD"]["value"] - 1,
        "empty": child["A152"]["empty"] <= parent["A152"]["empty"] + 3,
        "no_new_timeouts": all(
            child[p]["timeouts"] <= parent[p]["timeouts"] for p in names
        ),
    }
    return {
        "status": "COMPLETE",
        "value": "pass" if all(checks.values()) else "fail",
        "checks": checks,
    }


def score_parent(launch, shared_inputs, collected, output):
    from v25_parent_eval import validate_plan

    plan = json.loads((launch / "plan.local.json").read_text())
    preflight = json.loads((launch / "cpu-preflight.json").read_text())
    if output.exists() or sha(launch / "plan.local.json") != preflight["plan_sha256"]:
        raise ValueError("Preserve measurements and require the sealed parent plan")
    validate_plan(plan)
    provenance = json.loads((collected / "input-provenance.json").read_text())
    for key, expected in {
        "job": plan["job"],
        "file_pins": plan["pins"],
        "fit_spec": plan["config"]["fixed_fit_spec"],
        "tool_cards": plan["tool_cards"],
        "training": False,
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
    }.items():
        if provenance.get(key) != expected:
            raise ValueError("Remote parent provenance differs: " + key)
    panels = local_panels(
        plan, preflight, launch, shared_inputs, collected / "predictions", output
    )
    result = {
        "job": plan["job"],
        "checkpoint": plan.get("parent_checkpoint", "F5-c1646"),
        "arm": "parent-baseline" if plan.get("variants") == ["off"] else "K-P2",
        "panels": panels,
        "verdict": {"status": "BASELINE_ONLY", "value": None}
        if plan.get("variants") == ["off"]
        else kp2_verdict(panels),
        "complete": all(
            panels.get(v, {}).get(name, {}).get("complete", False)
            for v in plan.get("variants", ["off", "on"])
            for name in ("A152", "H20", "SYNTH_HOLD")
        ),
        "measurement_contract": measurement_contract(plan["config"]),
        "plan_sha256": preflight["plan_sha256"],
        "cards_sha256": plan["tool_cards"]["sha256"] if plan["tool_cards"] else None,
        "local_scoring_sha256": preflight["local_scoring_sha256"],
        "score_on": "Mac CPU",
        "weights_downloaded": False,
    }
    atomic_json(output / "report.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    measure = modes.add_parser("score")
    for name in ("launch", "shared-inputs", "collected", "output"):
        measure.add_argument("--" + name, type=Path, required=True)
    measure.add_argument("--parent-report", type=Path)
    parent = modes.add_parser("parent")
    for name in ("launch", "shared-inputs", "collected", "output"):
        parent.add_argument("--" + name, type=Path, required=True)
    group = modes.add_parser("group")
    for name in ("config", "scoring", "predictions", "output"):
        group.add_argument("--" + name, type=Path, required=True)
    group.add_argument("--group", choices=("train", "synth"), required=True)
    args = vars(parser.parse_args())
    mode = args.pop("mode")
    if mode == "score":
        print(json.dumps(score(**args)))
    elif mode == "parent":
        print(json.dumps(score_parent(**args)))
    else:
        args["config"] = json.loads(args["config"].read_text())
        score_group(**args)


if __name__ == "__main__":
    main()
