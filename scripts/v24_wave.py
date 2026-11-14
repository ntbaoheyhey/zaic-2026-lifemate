"""Bound v24 waves with an exact parent, a fresh cosine, and a matched pilot."""

from __future__ import annotations

import argparse
import copy
import json
import math
import os
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from v22_training import batch_positions, fingerprint, training_epoch_rows

from lifemate.run_io import atomic_json


def configure(
    parent,
    state,
    name,
    pools,
    pins,
    *,
    sources=3600,
    synth_share=None,
    wave="W2a",
    seed=None,
    hours=None,
    hypothesis=None,
):
    """Preserve optimizer counters and natural pools; declare the new data phase."""
    if wave == "W2a":
        if name not in {"F4syn-c", "F5-c", "F4-c", "F5-S50", "F5syn-c"}:
            raise ValueError("Require an authorized W2a arm")
        expected_parent = "F5" if name == "F5-S50" else name.removesuffix("-c")
        if parent["arm_name"] != expected_parent:
            raise ValueError("W2a must start from its named parent's final checkpoint")
        required_share = 0.5 if name == "F5-S50" else 0.3 if "syn" in name else None
        if synth_share != required_share or seed is not None or hours is not None:
            raise ValueError("Use the authorized W2a recipe and synthetic share")
        hours = 9
    elif wave == "W2b":
        if (
            not name.startswith("W2b-")
            or not isinstance(hypothesis, str)
            or not hypothesis.strip()
        ):
            raise ValueError("W2b requires a named arm and a written hypothesis")
        hours = 10.5 if hours is None else hours
        if not 0 < hours <= 10.5 or synth_share not in (None, 0.3, 0.5):
            raise ValueError("Use the authorized W2b time cap and synthetic shares")
        if seed is not None and (type(seed) is not int or seed < 0):
            raise ValueError("Require an explicit nonnegative seed")
    else:
        raise ValueError("Unknown continuation wave")
    if type(sources) is not int or sources < 720 or sources % 720:
        raise ValueError("Wave sources must be a positive multiple of 720")
    if state["fingerprint"] != fingerprint(parent["arm"], parent["pool_pins"]):
        raise ValueError("Parent state differs from its frozen recipe")
    natural = {k: v for k, v in parent["pool_pins"].items() if k != "SYNTH"}
    if {k: v for k, v in pins.items() if k != "SYNTH"} != natural:
        raise ValueError("Natural data and noise pins must remain unchanged")
    if not parent["arm"]["final_all_data"] or state.get("nonfinite_loss"):
        raise ValueError("Require a finite all-train parent")
    result = copy.deepcopy(parent)
    for key in (
        "synth_pool_transition",
        "noisy_pool_transition",
        "epoch_order_override",
        "prior_probes",
        "pilot_panels",
        "public_checkpoint_sources",
    ):
        result.pop(key, None)
    arm = result["arm"]
    position = {k: state[k] for k in ("epoch", "cursor", "sources_seen")}
    target = copy.deepcopy(position)
    if synth_share is not None:
        counts = {
            k: len(pools[k]) if n == "all" else n for k, n in arm["datasets"].items()
        }
        total = sum(counts.values())
        synth = math.floor(total * synth_share)
        if len(pools.get("SYNTH", [])) < synth:
            raise ValueError("Insufficient accepted synthetic rows")
        remainder = total - counts["REPLAY_PUBLIC"] - counts["REPLAY_MASKED"] - synth
        # Preserve the parent natural gold/noisy proportion and REPLAY counts.
        gold = round(
            remainder * counts["GOLD_ALL"] / (counts["GOLD_ALL"] + counts["NOISY_ALL"])
        )
        arm["datasets"] = {
            **counts,
            "GOLD_ALL": gold,
            "NOISY_ALL": remainder - gold,
            "SYNTH": synth,
        }
        target.update(epoch=0, cursor=0)
    elif pins != parent["pool_pins"]:
        raise ValueError("An unchanged recipe requires every parent pool pin")
    if seed is not None and seed != arm["seed"]:
        arm["seed"] = seed
        target.update(epoch=0, cursor=0)
    arm.update(
        learning_rate=parent["arm"]["learning_rate"] / 2,
        warmup_ratio=0.03,
        time_cap_hours=hours,
        epochs=None,
    )
    result.update(
        arm_name=name,
        pool_pins=copy.deepcopy(pins),
        charged_seconds=0,
        checkpoint_interval=720,
        checkpoint_source_offset=state["sources_seen"],
        lr_schedule_offset=state["attempted_updates"],
        probe_score_drop_stop=False,
        pilot_panels=["H20", "A152", "SYNTH_HOLD"],
    )
    result["wave_transition"] = {
        "from_arm": copy.deepcopy(parent["arm"]),
        "from_pool_pins": copy.deepcopy(parent["pool_pins"]),
        "from_fingerprint": state["fingerprint"],
        "from_position": position,
        "to_fingerprint": fingerprint(arm, pins),
        "to_position": target,
        "attempted_updates": state["attempted_updates"],
    }
    epoch, cursor, seen, updates = target["epoch"], target["cursor"], 0, 0
    while seen < sources:
        rows = training_epoch_rows(result, pools, epoch)
        if cursor == len(rows):
            epoch, cursor = epoch + 1, 0
            continue
        positions = batch_positions(
            cursor, len(rows), arm["gradient_accumulation"], seen, 720
        )
        positions = positions[: sources - seen]
        seen += len(positions)
        cursor = positions[-1] + 1
        updates += 1
    result["planned_updates"] = updates
    result["wave_pilot"] = {
        "sources": 720,
        "total_sources": sources,
        "parent_sources": state["sources_seen"],
        "synth": synth_share is not None or bool(arm["datasets"].get("SYNTH")),
    }
    if wave == "W2b":
        result["wave_pilot"]["wave"] = wave
        result["wave_hypothesis"] = hypothesis.strip()
    return result


def validate_budget(plan, resume):
    """Keep the existing pilot mandatory within each user-approved wave budget."""
    wave = plan["config"].get("wave_pilot")
    if not wave:
        return
    kind = wave.get("wave", "W2a")
    limit = {"W2a": 9, "W2b": 10.5}.get(kind)
    if limit is None or not resume or not 0 < plan["hard_wall_seconds"] <= limit * 3600:
        raise ValueError("A wave requires its exact parent and authorized time cap")
    if kind == "W2b":
        if plan.get("authorization") != "USER-APPROVED v25-A W2b":
            raise ValueError("Require the W2b authorization")
        deadline = datetime.fromisoformat(plan.get("finish_by", ""))
        latest = datetime.fromisoformat("2026-11-15T23:00:00+07:00")
        if deadline.tzinfo is None or deadline > latest:
            raise ValueError("W2b must finish by Sunday 23:00 VN")


def resume_state(config, saved):
    transition = config["wave_transition"]
    expected = fingerprint(config["arm"], config["pool_pins"])
    if (
        fingerprint(transition["from_arm"], transition["from_pool_pins"])
        != transition["from_fingerprint"]
        or saved["fingerprint"] != transition["from_fingerprint"]
        or transition["to_fingerprint"] != expected
        or {k: saved[k] for k in ("epoch", "cursor", "sources_seen")}
        != transition["from_position"]
        or config["lr_schedule_offset"] != transition["attempted_updates"]
        or saved.get("attempted_updates", transition["attempted_updates"])
        != transition["attempted_updates"]
    ):
        raise ValueError("Wave must retain the exact parent optimizer and cursor")
    return {
        **copy.deepcopy(saved),
        **transition["to_position"],
        "fingerprint": expected,
    }


def verdict(child, parent, *, synth, parent_sources, pilot_sources=720):
    panels = {"A152", "SYNTH_HOLD", "H20"}
    for measurements, sources in (
        (parent, parent_sources),
        (child, parent_sources + pilot_sources),
    ):
        if any(
            p not in measurements or not measurements[p].get("complete") for p in panels
        ):
            return {"status": "INCOMPLETE", "value": None}
        if any(measurements[p]["sources_seen"] != sources for p in panels):
            raise ValueError("Pilot and parent must each use the exact checkpoint")
        if any(measurements[p].get("watchdog") != 50 for p in panels):
            raise ValueError("Pilot measurements require the 50-second watchdog")
    if child["A152"]["asr"] != parent["A152"]["asr"]:
        raise ValueError("Pilot and parent ASR differ")
    hold_minimum = parent["SYNTH_HOLD"]["value"] - 2
    if synth:
        hold_minimum = max(91.8, hold_minimum)
    checks = {
        "audio": child["A152"]["value"] >= parent["A152"]["value"] - 1,
        "empty": child["A152"]["empty"] <= parent["A152"]["empty"] + 2,
        "synth_hold": child["SYNTH_HOLD"]["value"] >= hold_minimum,
        "no_new_timeouts": all(
            child[p]["timeouts"] <= parent[p]["timeouts"] for p in panels
        ),
        "h20_timeouts": child["H20"]["timeouts"] < 8,
    }
    return {
        "status": "COMPLETE",
        "value": "pass" if all(checks.values()) else "fail",
        "checks": checks,
    }


def wait_for_pilot(config, work, checkpoint, deadline):
    wave = config["wave_pilot"]
    child, parent = {}, {}
    while time.monotonic() < deadline:
        child, parent = {}, {}
        for panel in ("A152", "SYNTH_HOLD", "H20"):
            for output, path in (
                (child, work / "evaluation" / checkpoint / (panel + ".summary.json")),
                (parent, work / "parent-evaluation" / (panel + ".summary.json")),
            ):
                if path.exists():
                    output[panel] = json.loads(path.read_text())
        result = verdict(
            child, parent, synth=wave["synth"], parent_sources=wave["parent_sources"]
        )
        if result["status"] == "COMPLETE":
            break
        if (work / "parent-evaluation/failed.json").exists() or any(
            (work / "evaluation" / checkpoint / (p + ".failed.json")).exists()
            for p in ("A152", "SYNTH_HOLD", "H20")
        ):
            break
        time.sleep(2)
    else:
        result = {
            "status": "INCOMPLETE",
            "value": None,
            "reason": "pilot-evaluation-time-cap",
        }
    result.update(checkpoint=checkpoint, measurements=child, parent_measurements=parent)
    atomic_json(work / "pilot-verdict.json", result)
    print(json.dumps({"metric": "pilot_verdict", **result}), flush=True)
    return result


def monitor_parent(config_path, parent, work, seconds):
    """Measure the frozen parent on GPU 1 before processing child checkpoints."""
    from v22_evaluate import monitor

    def terminate(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGINT, terminate)
    deadline = time.monotonic() + seconds
    for panel in ("H20", "A152", "SYNTH_HOLD"):
        for attempt in range(1, 4):
            destination = work / "parent-evaluation" / f"{panel}-attempt-{attempt}"
            destination.mkdir(parents=True, exist_ok=False)
            with (destination / "process.log").open("w") as log:
                command = [
                    sys.executable,
                    str(Path(__file__).with_name("v22_evaluate.py")),
                    "panel",
                    "--config",
                    str(config_path),
                    "--checkpoint",
                    str(parent),
                    "--panel",
                    panel,
                    "--output",
                    str(destination),
                ]
                process = subprocess.Popen(
                    command,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
                try:
                    code = process.wait(timeout=max(1, deadline - time.monotonic()))
                except subprocess.TimeoutExpired:
                    atomic_json(
                        work / "parent-evaluation/failed.json",
                        {"panel": panel, "reason": "time-cap"},
                    )
                    return
                finally:
                    if process.poll() is None:
                        os.killpg(process.pid, signal.SIGTERM)
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            os.killpg(process.pid, signal.SIGKILL)
                            process.wait()
            if code == 0 and (destination / "summary.json").exists():
                atomic_json(
                    work / "parent-evaluation" / (panel + ".summary.json"),
                    json.loads((destination / "summary.json").read_text()),
                )
                break
        else:
            atomic_json(
                work / "parent-evaluation/failed.json", {"panel": panel, "attempts": 3}
            )
            return
    monitor(config_path, work, deadline)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("config", "parent", "work"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--seconds", type=float, required=True)
    args = parser.parse_args()
    monitor_parent(args.config, args.parent, args.work, args.seconds)


if __name__ == "__main__":
    main()
