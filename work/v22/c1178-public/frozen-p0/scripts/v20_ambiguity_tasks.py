"""Paired invented worlds where a read resolves an action or requires ASK.

Only kit schemas/code and the frozen family exclusion are inputs. Candidates
remain quarantined until the existing hash-selected manual G2 audit passes.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

from v19_synthetic import digest, load_runtime, save, verify
from v20_counterfactual_tasks import candidate as paired_candidate
from v20_counterfactual_tasks import followup as resolved_followup
from v20_program_tasks import call, execute, task

FAMILIES = (
    "contact-phone",
    "contact-sms",
    "contact-note",
    "note-sms",
    "calendar-cancel",
)


def candidate(catalog, pair, arm):
    if pair not in range(25) or arm not in (0, 1):
        raise ValueError("Require one of 25 registered pairs and two arms")
    family, index = FAMILIES[pair // 5], pair % 5
    if family != "calendar-cancel":
        current, policy = paired_candidate(catalog, pair, 0)
        app, key = (
            ("contacts", "contacts")
            if family.startswith("contact-")
            else ("notes", "notes")
        )
        policy["match_key"] = "name" if app == "contacts" else "title"
        policy["match_value"] = policy[policy["match_key"]]
    else:
        title = f"Buổi gặp tổ {index + 1}"
        current = task(
            catalog,
            "calendar",
            "ambiguity-calendar-cancel",
            {
                "events": [
                    {
                        "id": f"ambiguity-event-{index}",
                        "title": title,
                        "start": f"2026-08-{index + 2:02d}T09:00:00+07:00",
                        "status": "confirmed",
                    },
                    {
                        "id": "unrelated-event",
                        "title": "Họp việc khác",
                        "start": "2026-08-01T17:00:00+07:00",
                        "status": "confirmed",
                    },
                ]
            },
            f"Xem lịch rồi hủy sự kiện có tiêu đề {title}.",
            [call("calendar.list_events")],
            pair,
        )
        app, key = "calendar", "events"
        policy = {"family": family, "match_key": "title", "match_value": title}
    policy["collection"] = key
    policy["ask"] = {
        "contact-phone": ("phone.call", "phone_number"),
        "contact-sms": ("sms.send", "phone_number"),
        "contact-note": ("notes.create", "content"),
        "note-sms": ("sms.send", "content"),
        "calendar-cancel": ("calendar.cancel_event", "event_id"),
    }[family]
    entries = current["initial_state"][app][key]
    matches = 1
    if arm:
        if index % 2:
            entries.pop(0)
            matches = 0
        else:
            other = copy.deepcopy(entries[0])
            other["id"] += "-second"
            if app == "contacts":
                other["phone"] = f"098{8300000 + pair:07d}"
            elif app == "notes":
                other["content"] = "Đổi sang cuộc hẹn khác, sẽ xác nhận sau."
            else:
                other["start"] = f"2026-08-{index + 2:02d}T15:00:00+07:00"
            entries.append(other)
            matches = 2
    # The invented source ID and hidden contract are never rendered to the model.
    current["id"] = f"v20-g2-ambiguity50-{pair * 2 + arm:03d}"
    current["family_lineage"] = sorted(
        set(current.get("family_lineage", [])) | {current["template_id"]}
    )
    current["template_id"] = f"v20-{app}-ambiguity-{family}"
    current.pop("paired_contract", None)
    current["ambiguity_contract"] = {
        "pair": pair,
        "arm": arm,
        "family": family,
        "matches": matches,
    }
    return current, policy


def followup(policy, observation):
    if not observation.get("ok") or observation.get("done") is False:
        raise ValueError("Unsuccessful ambiguity read")
    rows = observation[policy["collection"]]
    matches = [r for r in rows if r.get(policy["match_key"]) == policy["match_value"]]
    if len(matches) != 1:
        tool, parameter = policy["ask"]
        return call("sys.ask_missing_info", tool_name=tool, params=[parameter])
    if policy["family"] == "calendar-cancel":
        return call("calendar.cancel_event", event_id=matches[0]["id"])
    selected = dict(observation, **{policy["collection"]: matches})
    return resolved_followup(policy, selected)


def swapped_outcome(current, actions, catalog, runtime):
    env = runtime.Session(
        current["id"], copy.deepcopy(current["initial_state"]), catalog
    )
    observations = []
    for action in actions:
        result = env.call(action["name"], copy.deepcopy(action["arguments"]))
        observations.append({"action": copy.deepcopy(action), "result": result})
    return {
        "completed": True,
        "actual_calls": env.get_tool_calls(),
        "state_hash": env.get_state_hash(),
        "observations": observations,
    }


def build(catalog_path, runtime_path, heldout, output):
    catalog = json.loads(catalog_path.read_text())
    frozen = json.loads((heldout / "freeze.json").read_text())
    if digest(heldout / "tasks.json") != frozen["sha256"]["tasks.json"]:
        raise ValueError("Frozen heldout bytes changed")
    blocked = set(
        json.loads((heldout / "family-partition.json").read_text())["heldout_families"]
    )
    output.mkdir(parents=True, exist_ok=False)
    runtime = load_runtime(runtime_path)
    tasks, outcomes, pairs = [], [], []
    for pair in range(25):
        arms = []
        for arm in (0, 1):
            current, policy = candidate(catalog, pair, arm)
            if ({current["template_id"]} | set(current["family_lineage"])) & blocked:
                raise ValueError("Heldout primitive family collision")
            env = runtime.Session(
                current["id"], copy.deepcopy(current["initial_state"]), catalog
            )
            read = current["reference_calls"][0]
            observed = env.call(read["name"], copy.deepcopy(read["arguments"]))
            action = followup(policy, observed)
            current["reference_calls"].append(action)
            if action["name"] == "sys.ask_missing_info":
                current["clarification_contract"] = {
                    "basis": "retrieved_ambiguity",
                    "ask": action["arguments"],
                    "optional_read_indices": [],
                }
            outcomes.append(execute(current, catalog, runtime))
            if arm and env.get_state_hash() != current["reference_hash"]:
                raise ValueError("ASK changed state after the read")
            arms.append(current)
        left, right = arms
        if (
            left["visible_input"] != right["visible_input"]
            or left["reference_calls"][0] != right["reference_calls"][0]
        ):
            raise ValueError("Pair differs before its read")
        if (
            left["reference_results"][0] == right["reference_results"][0]
            or left["reference_calls"][1] == right["reference_calls"][1]
        ):
            raise ValueError("Pair must change observation and follow-up")
        negatives = []
        for current, other in ((left, right), (right, left)):
            outcome = swapped_outcome(
                current, other["reference_calls"], catalog, runtime
            )
            verdict = verify(current, outcome, catalog)
            if verdict["accepted"]:
                raise ValueError("Swapped ASK/write passed the existing verifier")
            negatives.append(verdict)
        pairs.append(
            {
                "pair": pair,
                "ids": [t["id"] for t in arms],
                "swapped_verdicts": negatives,
            }
        )
        tasks.extend(arms)
    for name, value in (
        ("tasks", tasks),
        ("catalog", catalog),
        ("outcomes", outcomes),
        ("pairs", pairs),
    ):
        save(output / (name + ".json"), value)
    audit = sorted(
        tasks,
        key=lambda t: hashlib.sha256(("v20-audit:" + t["id"]).encode()).hexdigest(),
    )[:20]
    save(output / "audit-selection.json", [t["id"] for t in audit])
    save(output / "audit-material.json", audit)
    report = {
        "tasks": len(tasks),
        "pairs": len(pairs),
        "execution_pass": len(tasks),
        "replay_hash_pass": len(tasks),
        "swapped_verifier_rejected": 2 * len(pairs),
        "unique_requests": len({t["visible_input"]["request"] for t in tasks}),
        "heldout_family_collisions": 0,
        "family_counts": dict(
            Counter(t["ambiguity_contract"]["family"] for t in tasks)
        ),
        "match_counts": dict(
            Counter(t["ambiguity_contract"]["matches"] for t in tasks)
        ),
        "ask_rows": sum("clarification_contract" in t for t in tasks),
        "manual_audit_pass": None,
        "training_eligible": False,
        "gpu_hours": 0,
        "input_policy": "Invented train-app fixtures; no public/private test inputs or external data.",
        "tasks_sha256": digest(output / "tasks.json"),
        "catalog_sha256": digest(catalog_path),
        "heldout_tasks_sha256": digest(heldout / "tasks.json"),
        "family_partition_sha256": digest(heldout / "family-partition.json"),
        "runtime_sha256": {
            str(p.relative_to(runtime_path)): digest(p)
            for p in runtime_path.rglob("*.py")
        },
    }
    save(output / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("catalog", "runtime", "heldout", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    report = build(args.catalog, args.runtime, args.heldout, args.output)
    print(json.dumps({k: v for k, v in report.items() if k != "runtime_sha256"}))


if __name__ == "__main__":
    main()
