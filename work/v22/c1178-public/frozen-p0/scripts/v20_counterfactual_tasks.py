"""Invent paired train-app worlds requiring observation-dependent follow-ups.

The input accepts only kit code/catalog and a frozen family exclusion. Every
candidate remains quarantined until the existing manual G2 audit accepts it.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

from v19_synthetic import digest, load_runtime, save
from v20_dependency_tasks import candidate as dependency_candidate
from v20_dependency_tasks import followup as dependency_followup
from v20_program_tasks import call, execute, task

FAMILIES = (
    "contact-phone",
    "contact-sms",
    "contact-note",
    "note-sms",
    "battery-branch",
)


def candidate(catalog, pair, arm):
    if pair not in range(25) or arm not in (0, 1):
        raise ValueError("Require one of 25 registered pairs and two arms")
    family = FAMILIES[pair // 5]
    index = pair % 5
    if family.startswith("contact-"):
        current, policy = dependency_candidate(catalog, (pair // 5) * 10 + index)
        current["initial_state"]["contacts"]["contacts"][0]["phone"] = (
            f"09{4 + arm}{6100000 + pair:07d}"
        )
    elif family == "note-sms":
        title = f"Lời nhắn số {index + 1}"
        phone = f"096{7200000 + index:07d}"
        contents = (
            f"Hẹn gặp ở cổng phía đông lúc {9 + index} giờ.",
            f"Hoãn cuộc họp tháng {index + 1}, tôi sẽ gửi tài liệu sau.",
        )
        current = task(
            catalog,
            "notes",
            "counterfactual-note-sms",
            {
                "notes": [
                    {
                        "id": f"paired-note-{index}",
                        "title": title,
                        "content": contents[arm],
                    },
                    {
                        "id": "unrelated-note",
                        "title": "Việc khác",
                        "content": "Mua giấy.",
                    },
                ]
            },
            f"Đọc ghi chú có tiêu đề {title}, rồi gửi nguyên nội dung ghi chú đó "
            f"qua SMS đến số {phone}.",
            [call("notes.list")],
            pair,
        )
        other = task(
            catalog, "sms", "counterfactual-note-sms", {"messages": []}, "", [], pair
        )
        current["source_apps"].append("sms")
        current["initial_state"]["sms"] = other["initial_state"]["sms"]
        current["initial_state"]["_meta"]["tools"] += other["initial_state"]["_meta"][
            "tools"
        ]
        current["visible_input"]["context"]["installed_apps"].update(
            other["visible_input"]["context"]["installed_apps"]
        )
        policy = {"family": family, "title": title, "phone": phone}
    else:
        threshold = 50 + index * 5
        current = task(
            catalog,
            "robot_vacuum",
            "counterfactual-battery-branch",
            {
                "battery": threshold - 1 + arm,
                "rooms": ["bếp", "phòng khách"],
                "status": "docked",
            },
            f"Kiểm tra pin robot. Chỉ khi pin còn ít nhất {threshold}% thì cho robot "
            "hút bụi toàn bộ nhà; nếu thấp hơn thì để nguyên, không khởi động.",
            [call("robot_vacuum.get_status")],
            pair,
        )
        policy = {"family": family, "threshold": threshold}
    current["id"] = f"v20-g2-counterfactual50-{pair * 2 + arm:03d}"
    # Keep the original family in the lineage so renaming never evades exclusion.
    current["family_lineage"] = [current["template_id"]]
    current["template_id"] = f"v20-{current['app']}-counterfactual-{family}"
    current["paired_contract"] = {"pair": pair, "arm": arm, "family": family}
    return current, policy


def followup(policy, observation):
    if not observation.get("ok") or observation.get("done") is False:
        raise ValueError("Unsuccessful paired read")
    family = policy["family"]
    if family.startswith("contact-"):
        return dependency_followup(policy, observation)
    if family == "battery-branch":
        return (
            call("robot_vacuum.start", mode="vacuum")
            if observation["battery"] >= policy["threshold"]
            else None
        )
    if family != "note-sms":
        raise ValueError("Unknown paired family")
    matches = [n for n in observation["notes"] if n["title"] == policy["title"]]
    if len(matches) != 1:
        raise ValueError("Paired note must be unambiguous")
    return call("sms.send", phone_number=policy["phone"], content=matches[0]["content"])


def replay_state(current, actions, catalog, runtime):
    env = runtime.Session(
        current["id"], copy.deepcopy(current["initial_state"]), catalog
    )
    for action in actions:
        result = env.call(action["name"], copy.deepcopy(action["arguments"]))
        if not result.get("ok") or result.get("done") is False:
            raise ValueError("Negative control must remain schema-valid")
    return env.get_state(), env.get_state_hash()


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
            observation = env.call(read["name"], copy.deepcopy(read["arguments"]))
            action = followup(policy, observation)
            if action is not None:
                current["reference_calls"].append(action)
            outcomes.append(execute(current, catalog, runtime))
            arms.append(current)
        left, right = arms
        if left["visible_input"] != right["visible_input"]:
            raise ValueError("Pair exposes different request/context before its read")
        if left["reference_calls"][0] != right["reference_calls"][0]:
            raise ValueError("Pair read action changed")
        if left["reference_results"][0] == right["reference_results"][0]:
            raise ValueError("Pair observation did not change")
        if left["reference_calls"][1:] == right["reference_calls"][1:]:
            raise ValueError("Pair follow-up did not change")
        negative = []
        hash_changed = []
        for current, other in ((left, right), (right, left)):
            expected, expected_hash = replay_state(
                current, current["reference_calls"], catalog, runtime
            )
            swapped, swapped_hash = replay_state(
                current, other["reference_calls"], catalog, runtime
            )
            if expected_hash != current["reference_hash"]:
                raise ValueError("Reference replay drift in negative control")
            negative.append(expected != swapped)
            hash_changed.append(expected_hash != swapped_hash)
        if not all(negative):
            raise ValueError(
                f"Swapped follow-up preserves full reference state: pair={pair}"
            )
        pairs.append(
            {
                "pair": pair,
                "ids": [t["id"] for t in arms],
                "swapped_state_rejected": negative,
                "swapped_hash_rejected": hash_changed,
            }
        )
        tasks.extend(arms)
    save(output / "tasks.json", tasks)
    save(output / "catalog.json", catalog)
    save(output / "outcomes.json", outcomes)
    save(output / "pairs.json", pairs)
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
        "swapped_state_rejected": sum(sum(p["swapped_state_rejected"]) for p in pairs),
        "swapped_hash_rejected": sum(sum(p["swapped_hash_rejected"]) for p in pairs),
        "unique_requests": len({t["visible_input"]["request"] for t in tasks}),
        "heldout_family_collisions": 0,
        "family_counts": dict(Counter(t["paired_contract"]["family"] for t in tasks)),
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
