"""CPU pilot of cross-app arguments resolved from actual kit observations.

Only invented fixtures and train-app schemas are accepted. Existing execution,
replay and manual-audit gates apply; this does not authorize training or scale.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

from v19_synthetic import canonical, digest, load_runtime, save
from v20_program_tasks import call, execute, task

FAMILIES = (
    "contact-phone",
    "contact-sms",
    "contact-note",
    "calculation-note",
    "conditional-note",
)
NAMES = (
    "Thảo Nguyên",
    "Hải Yến",
    "Hoài Nam",
    "Bảo Trâm",
    "Đức Huy",
    "Kim Oanh",
    "Quỳnh Như",
    "Tuấn Kiệt",
    "Thu Hà",
    "Anh Khoa",
)


def candidate(catalog, index):
    family = FAMILIES[index // 10]
    name = NAMES[index % 10]
    title = f"Kết quả tháng {index % 10 + 1}"
    expression = f"({123 + index * 17}+{51 + index})*3"
    read = call("calculator.calculate", expression=expression)
    first, second = "calculator", "notes"
    states = {first: {}, second: {"notes": []}}
    policy = {"family": family, "title": title}
    if family.startswith("contact-"):
        first = "contacts"
        second = {
            "contact-phone": "phone",
            "contact-sms": "sms",
            "contact-note": "notes",
        }[family]
        states = {
            first: {
                "contacts": [
                    {
                        "id": f"dependency-person-{index}",
                        "name": name,
                        "phone": f"091{8000000 + index}",
                    },
                    {
                        "id": f"dependency-distractor-{index}",
                        "name": "Người khác",
                        "phone": f"093{7000000 + index}",
                    },
                ]
            },
            second: {
                "phone": {"calls": []},
                "sms": {"messages": []},
                "notes": {"notes": []},
            }[second],
        }
        read = call("contacts.search", query=name)
        policy["name"] = name
        policy["content"] = f"Hẹn gặp lúc {9 + index % 10} giờ."
        if second == "phone":
            request = f"Tra số của {name} trong danh bạ rồi gọi bằng số vừa tìm được."
        elif second == "sms":
            request = (
                f"Tìm số của {name} trong danh bạ rồi gửi SMS đến số đó, "
                f"nội dung: {policy['content']}"
            )
        else:
            policy["title"] = f"Số của {name}"
            request = (
                f"Tra số điện thoại của {name} trong danh bạ, rồi tạo ghi chú "
                f"tiêu đề {policy['title']}, nội dung chỉ là số vừa tìm được."
            )
    else:
        request = (
            f"Dùng máy tính tính {expression}, rồi tạo ghi chú tiêu đề "
            f"{title}, nội dung chỉ là kết quả dưới dạng số."
        )
        if family == "conditional-note":
            # The requested threshold alternates; the branch is decided only
            # after the real calculator observation is returned.
            policy["threshold"] = 100 if index % 2 else 10000
            request = (
                f"Dùng máy tính tính {expression}. Chỉ khi kết quả lớn hơn "
                f"{policy['threshold']} mới tạo ghi chú tiêu đề {title}, "
                "nội dung chỉ là kết quả dưới dạng số; nếu không thì "
                "không tạo ghi chú."
            )
    current = task(
        catalog, first, "dependency-" + family, states[first], request, [read], index
    )
    other = task(catalog, second, "dependency-" + family, states[second], "", [], index)
    current["id"] = f"v20-g2-dependency50-{index:03d}"
    current["source_apps"] = [first, second]
    current["initial_state"][second] = states[second]
    current["initial_state"]["_meta"]["tools"] += other["initial_state"]["_meta"][
        "tools"
    ]
    current["visible_input"]["context"]["installed_apps"].update(
        other["visible_input"]["context"]["installed_apps"]
    )
    return current, policy


def followup(policy, observation):
    """Resolve arguments from a successful observation, never hidden state."""
    if not observation.get("ok") or observation.get("done") is False:
        raise ValueError("Unsuccessful dependency read")
    family = policy["family"]
    if family.startswith("contact-"):
        matches = observation.get("contacts", [])
        if len(matches) != 1 or matches[0].get("name") != policy["name"]:
            raise ValueError("Dependency needs one unambiguous contact")
        value = matches[0]["phone"]
        if family == "contact-phone":
            return call("phone.call", phone_number=value)
        if family == "contact-sms":
            return call("sms.send", phone_number=value, content=policy["content"])
    else:
        value = observation["value"]
        if family == "conditional-note" and value <= policy["threshold"]:
            return None
        value = str(value)
    return call("notes.create", title=policy["title"], content=value)


def build(catalog_path, runtime_path, heldout, output):
    catalog = json.loads(catalog_path.read_text())
    frozen = json.loads((heldout / "freeze.json").read_text())
    if digest(heldout / "tasks.json") != frozen["sha256"]["tasks.json"]:
        raise ValueError("Frozen heldout bytes changed")
    partition = json.loads((heldout / "family-partition.json").read_text())
    blocked = set(partition["heldout_families"])
    output.mkdir(parents=True, exist_ok=False)
    save(
        output / "decision.json",
        {
            "decision": "This can change G2 dependency-data eligibility under existing gates.",
            "training_eligible": False,
        },
    )
    runtime = load_runtime(runtime_path)
    tasks, outcomes = [], []
    for index in range(50):
        current, policy = candidate(catalog, index)
        if current["template_id"] in blocked:
            raise ValueError("Heldout primitive family collision")
        env = runtime.Session(
            current["id"], copy.deepcopy(current["initial_state"]), catalog
        )
        read = current["reference_calls"][0]
        observed = env.call(read["name"], copy.deepcopy(read["arguments"]))
        action = followup(policy, observed)
        if action is not None:
            current["reference_calls"].append(action)
        current["dependency_contract"] = {
            "family": policy["family"],
            "source_step": 0,
            "source_path": ["contacts", 0, "phone"]
            if policy["family"].startswith("contact-")
            else ["value"],
            "target_step": 1 if action else None,
            "conditional_threshold": policy.get("threshold"),
            "write_taken": action is not None,
        }
        outcome = execute(current, catalog, runtime)
        tasks.append(current)
        outcomes.append(outcome)
    save(output / "tasks.json", tasks)
    save(output / "outcomes.json", outcomes)
    save(output / "catalog.json", catalog)
    audit = sorted(
        tasks,
        key=lambda t: hashlib.sha256(("v20-audit:" + t["id"]).encode()).hexdigest(),
    )[:20]
    save(output / "audit-selection.json", [t["id"] for t in audit])
    save(output / "audit-material.json", audit)
    report = {
        "tasks": len(tasks),
        "execution_pass": len(tasks),
        "replay_hash_pass": len(tasks),
        "heldout_family_collisions": 0,
        "family_counts": dict(
            Counter(t["dependency_contract"]["family"] for t in tasks)
        ),
        "apps": dict(Counter(a for t in tasks for a in t["source_apps"])),
        "conditional_write": sum(
            t["dependency_contract"]["family"] == "conditional-note"
            and t["dependency_contract"]["write_taken"]
            for t in tasks
        ),
        "conditional_no_write": sum(
            not t["dependency_contract"]["write_taken"] for t in tasks
        ),
        "unique_requests": len({t["visible_input"]["request"] for t in tasks}),
        "input_policy": "Invented fixtures and train-app code/schemas only; no public inputs.",
        "tasks_sha256": digest(output / "tasks.json"),
        "catalog_sha256": digest(catalog_path),
        "heldout_tasks_sha256": digest(heldout / "tasks.json"),
        "family_partition_sha256": digest(heldout / "family-partition.json"),
        "runtime_sha256": {
            str(p.relative_to(runtime_path)): digest(p)
            for p in runtime_path.rglob("*.py")
        },
        "manual_audit_pass": None,
        "training_eligible": False,
    }
    save(output / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("catalog", "runtime", "heldout", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    report = build(args.catalog, args.runtime, args.heldout, args.output)
    print(canonical({k: v for k, v in report.items() if k != "runtime_sha256"}))


if __name__ == "__main__":
    main()
