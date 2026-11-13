"""Bound v23.4 pilots without resetting their training schedule or optimizer."""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path


def continue_passed_pilot(
    parent_plan, collected, job, decision, *, segment_seconds=39600
):
    """Spend the rest of this segment from the exact passing pilot state."""
    from v22_continue import continuation

    if (
        not parent_plan.get("pilot")
        or decision.get("status") != "COMPLETE"
        or decision.get("value") != "pass"
        or not decision.get("checks")
        or any(value is not True for value in decision["checks"].values())
    ):
        raise ValueError("Require a complete passing pilot verdict")
    if type(segment_seconds) is not int or not 0 < segment_seconds <= 39600:
        raise ValueError("A segment must be at most eleven hours")
    wall = json.loads((Path(collected) / "wall-result.json").read_text())
    elapsed = wall["elapsed_seconds"]
    if not math.isfinite(elapsed) or elapsed < 0:
        raise ValueError("Invalid measured pilot time")
    remaining = int(segment_seconds - elapsed)
    if remaining <= 0:
        raise ValueError("Pilot exhausted this segment's time cap")
    plan = continuation(parent_plan, collected, job)
    plan.pop("pilot")
    plan["config"].pop("pilot_panels", None)
    plan["hard_wall_seconds"] = min(plan["hard_wall_seconds"], remaining)
    plan["pilot_continuation"] = {
        "parent_job": parent_plan["job"],
        "verdict": copy.deepcopy(decision),
        "segment_seconds": segment_seconds,
        "pilot_elapsed_seconds": elapsed,
    }
    return plan


def configure(plan, *, sources=120, seconds=5400, synth_hold=False):
    if type(sources) is not int or sources < 1:
        raise ValueError("Pilot sources must be a positive integer")
    if type(seconds) is not int or not 0 < seconds <= 7200:
        raise ValueError("Pilot budget must be at most two hours")
    result = copy.deepcopy(plan)
    if result.get("smoke") or not result.get("training"):
        raise ValueError("Pilots use the real training path")
    result["authorization"] = "USER-APPROVED v23.4-AB"
    result["hard_wall_seconds"] = min(seconds, result["hard_wall_seconds"])
    result["pilot"] = {"max_sources": sources, "resume_required_after_pass": True}
    panels = ["H20", "A152"]
    if synth_hold:
        panels.append("SYNTH_HOLD")
    result["config"]["pilot_panels"] = panels
    return result


def verdict(arm, measured, control=None, *, reference_h20=None):
    """Return no quality verdict when required full measurements are unavailable."""
    required = {"H20", "A152"} if arm != "F4syn" else {"A152", "SYNTH_HOLD"}
    for rows in [measured] + ([control] if control is not None else []):
        if any(p not in rows or not rows[p].get("complete") for p in required):
            return {"status": "INCOMPLETE", "value": None}
        if len({rows[p]["sources_seen"] for p in required}) != 1:
            raise ValueError("Pilot measurements must use one checkpoint")
        if any(rows[p].get("watchdog_seconds", 50) != 50 for p in required):
            raise ValueError("Pilot comparisons require the 50-second watchdog")
    if control is not None:
        if measured["A152"]["sources_seen"] != control["A152"]["sources_seen"]:
            raise ValueError("Pilot and control sources must match")
        if measured["A152"]["asr"] != control["A152"]["asr"]:
            raise ValueError("Pilot and control ASR must match")
    audio = measured["A152"]
    if arm in {"F4w", "F4syn"}:
        if control is None:
            return {"status": "INCOMPLETE", "value": None}
        ref = control["A152"]
        checks = {
            "audio": audio["value"] >= ref["value"] - (0.5 if arm == "F4w" else 1),
            "empty": audio["empty"] <= ref["empty"] + 2,
        }
        if arm == "F4w":
            checks["h20"] = measured["H20"]["value"] >= control["H20"]["value"] - 10
        else:
            # User amendment: the original control + 10 exceeded the score ceiling.
            checks["synth_hold"] = measured["SYNTH_HOLD"]["value"] >= 91.8
    else:
        if reference_h20 is None:
            return {"status": "INCOMPLETE", "value": None}
        if measured["H20"]["sources_seen"] != reference_h20["sources_seen"]:
            raise ValueError("Fresh pilot H20 reference sources must match")
        checks = {
            "h20": measured["H20"]["value"] >= reference_h20["value"] - 10,
            "audio": audio["value"] >= 47.32,
            "empty": audio["empty"] <= 68,
        }
    return {
        "status": "COMPLETE",
        "value": "pass" if all(checks.values()) else "fail",
        "checks": checks,
    }
