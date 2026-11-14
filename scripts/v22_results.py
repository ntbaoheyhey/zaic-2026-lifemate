"""Record collected checkpoint measurements once on the shared v22 bus."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from autopilot_state import locked
from v22_jobs import digest


def measurement_rows(summary, config, job, stamp, pin):
    """Keep smoke subsets out of full-panel metrics and mark all-data alarms."""
    panel = summary["panel"]
    expected = {"H20": 20, "A152": 152, "H150": 150, "SYNTH_HOLD": 100}[panel]
    audio = panel == "A152"
    if (
        summary.get("complete") is not True
        or summary["samples"] != expected
        or summary["watchdog"] != 50
        or summary["arm"] != config["arm_name"]
        or summary["final_all_data"] != config["arm"]["final_all_data"]
        or summary["asr"] != (config["asr_name"] if audio else "gold")
    ):
        raise ValueError("Require a complete registered panel from the selected arm")
    common = {
        "session": "A",
        "time": stamp,
        "checkpoint": f"{summary['arm']}-c{summary['sources_seen']}",
        "arm": summary["arm"],
        "sources_seen": summary["sources_seen"],
        "empty": summary["empty"],
        "asr": summary["asr"],
        "asr_kind": summary.get("asr_kind") if audio else None,
        "batch_all_sample_clips": summary.get("batch_all_sample_clips", False),
        "job": job,
        "final_all_data": summary["final_all_data"],
        "collapse_alarm_only": summary["final_all_data"],
        "summary_sha256": pin,
    }
    budgets = [summary]
    if audio:
        at_30 = summary["at_30"]
        if at_30["watchdog"] != 30 or at_30["samples"] != expected:
            raise ValueError("The 30-second approximation must use the same panel")
        budgets.append(at_30)
    return [
        {
            **common,
            "metric": f"{panel}@{row['watchdog']}",
            **{
                key: row[key]
                for key in (
                    "value",
                    "timeouts",
                    "execution_errors",
                    "samples",
                    "watchdog",
                )
            },
        }
        for row in budgets
    ]


def collected_rows(plan, collected):
    collected = Path(collected)
    receipt = json.loads((collected / "collection.json").read_text())
    if plan.get("smoke") or receipt["job"] != plan["job"]:
        raise ValueError("Require the matching full training collection, not smoke")
    rows = []
    for path in sorted((collected / "fit/evaluation").glob("*/*.summary.json")):
        pin = digest(path.read_bytes())
        if receipt["files_sha256"].get(path.relative_to(collected).as_posix()) != pin:
            raise ValueError("Collected measurement differs from its receipt")
        summary = json.loads(path.read_text())
        if summary["checkpoint"] != path.parent.name:
            raise ValueError("Measurement names a different checkpoint")
        rows.extend(
            measurement_rows(summary, plan["config"], plan["job"], receipt["time"], pin)
        )
    if plan["config"].get("wave_pilot"):
        row = collected_wave_pilot(plan, collected, receipt)
        if row is not None:
            rows.append(row)
    return rows


def collected_wave_pilot(plan, collected, receipt):
    """Record the measured wave decision, separately from infrastructure gaps."""
    from v24_wave import verdict

    config = plan["config"]
    wave = config["wave_pilot"]
    path = collected / "fit/pilot-verdict.json"
    if not path.exists():
        return None
    if receipt["remote_status"] not in {
        "COMPLETE",
        "ERROR",
        "CANCELLED",
        "CANCEL_ACKNOWLEDGED",
    }:
        raise ValueError("Collect a terminal wave before recording its pilot")

    def checked(path):
        pin = digest(path.read_bytes())
        if receipt["files_sha256"].get(path.relative_to(collected).as_posix()) != pin:
            raise ValueError("Collected pilot differs from its receipt")
        return json.loads(path.read_text()), pin

    decision, pin = checked(path)
    checkpoint = decision["checkpoint"]
    if not checkpoint.startswith("c") or not checkpoint[1:].isdigit():
        raise ValueError("Invalid pilot checkpoint")
    child = decision.get("measurements", {})
    parent = decision.get("parent_measurements", {})
    for summaries, folder, sources in (
        (child, collected / "fit/evaluation" / checkpoint, int(checkpoint[1:])),
        (parent, collected / "fit/parent-evaluation", wave["parent_sources"]),
    ):
        for panel, summary in summaries.items():
            evidence, summary_pin = checked(folder / (panel + ".summary.json"))
            if (
                evidence != summary
                or summary["panel"] != panel
                or summary["sources_seen"] != sources
                or summary["checkpoint"] != f"c{sources:08d}"
            ):
                raise ValueError("Pilot decision differs from its measured panels")
            measurement_rows(summary, config, plan["job"], receipt["time"], summary_pin)
    measured = verdict(
        child,
        parent,
        synth=wave["synth"],
        parent_sources=wave["parent_sources"],
        pilot_sources=wave["sources"],
    )
    if (
        measured["status"] != decision["status"]
        or measured["value"] != decision["value"]
        or measured.get("checks") != decision.get("checks")
    ):
        raise ValueError("Stored pilot decision differs from measured verdict")
    audio = child.get("A152", {})
    return {
        "session": "A",
        "time": receipt["time"],
        "job": plan["job"],
        "arm": config["arm_name"],
        "checkpoint": f"{config['arm_name']}-c{int(checkpoint[1:])}",
        "sources_seen": int(checkpoint[1:]),
        "metric": "pilot_verdict",
        "value": measured["value"],
        "pilot_status": measured["status"],
        "checks": measured.get("checks"),
        "reason": decision.get("reason"),
        "timeouts": audio.get("timeouts"),
        "empty": audio.get("empty"),
        "asr": config["asr_name"],
        "watchdog": 50,
        "parent_sources_seen": wave["parent_sources"],
        "summary_sha256": pin,
    }


def identity(row):
    return tuple(
        row.get(key)
        for key in ("session", "job", "checkpoint", "metric", "asr", "watchdog")
    )


def append_results(path, rows):
    """Append without replacing B's records; repeated collection is a no-op."""
    path = Path(path)
    with locked(path):
        previous = (
            [json.loads(line) for line in path.read_text().splitlines()]
            if path.exists()
            else []
        )
        known = {identity(row): row for row in previous}
        added = []
        for row in rows:
            key = identity(row)
            if key in known:
                comparable = lambda item: {k: v for k, v in item.items() if k != "time"}
                if comparable(known[key]) != comparable(row):
                    raise ValueError("An existing measurement has different evidence")
                continue
            known[key] = row
            added.append(row)
        if added:
            payload = "".join(
                json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n"
                for row in added
            )
            with path.open("a", encoding="utf-8") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
        return len(added)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "collected", "results"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    rows = collected_rows(json.loads(args.plan.read_text()), args.collected)
    print(json.dumps({"measurements_added": append_results(args.results, rows)}))


if __name__ == "__main__":
    main()
