"""T024 fixed local simulator pilot; no models, hidden-state access or training.

Prepare projects archived context/identity. Execute sees only that projection.
Novelty is computed separately after execution against archived gold calls.
An existing run cannot resume or replace a slot. Every artifact is create-only.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import time
from collections import Counter
from pathlib import Path

FAMILIES = {
    "smart_home.light_set": (15, "smart_home.get_status", "devices", "device_id"),
    "door_lock.set_lock": (15, "door_lock.list_locks", "locks", "lock_id"),
    "household_chores.assign": (
        10,
        "household_chores.list_chores",
        "chores",
        "chore_id",
    ),
    "subscriptions.cancel": (
        10,
        "subscriptions.list",
        "subscriptions",
        "subscription_id",
    ),
}
TEMPLATES = {
    "light_on": "Đọc danh sách thiết bị rồi bật đúng một đèn có tên chính xác là {name}. Chỉ thay đổi trạng thái bật/tắt của đèn đó.",
    "light_off": "Đọc danh sách thiết bị rồi tắt đúng một đèn có tên chính xác là {name}. Chỉ thay đổi trạng thái bật/tắt của đèn đó.",
    "lock_true": "Đọc danh sách khóa rồi khóa đúng một cửa có tên chính xác là {name}. Chỉ thay đổi trạng thái khóa của cửa đó.",
    "lock_false": "Đọc danh sách khóa rồi mở khóa đúng một cửa có tên chính xác là {name}. Chỉ thay đổi trạng thái khóa của cửa đó.",
    "chore": "Đọc danh sách việc nhà và thành viên rồi giao đúng một việc có tên chính xác là {name} cho thành viên {assignee}. Chỉ thay đổi người được giao việc đó.",
    "subscription": "Đọc danh sách gói đăng ký rồi hủy đúng một gói đang hoạt động có tên chính xác là {name}. Chỉ hủy gói đó.",
}
INVENTORY_SHA = "fb4457f2e51cb607d954c5de97af7453e633bcd402d17489eb54713a9caf7a61"


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rank(value):
    return hashlib.sha256(value.encode()).hexdigest()


def equal(a, b):
    return canonical(a) == canonical(b)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def write_new(path, value):
    with Path(path).open("x") as stream:
        stream.write(canonical(value) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def select_slots(inventory, eligible):
    slots = []
    for tool, (quota, _, _, field) in FAMILIES.items():
        rows = [r for r in inventory if r["alternative_action"]["name"] == tool]
        ids = sorted(
            {r["id"] for r in rows}, key=lambda s: (rank("t024-source:" + s), s)
        )
        require(len(ids) >= quota, "insufficient_family_sources")
        for ident in ids[:quota]:
            require(ident in eligible, "ineligible_source")
            row = min(
                (r for r in rows if r["id"] == ident), key=lambda r: r["key_sha256"]
            )
            record = row["alternative_record"]
            require(
                not equal(record["id"], row["original_action"]["arguments"][field]),
                "original_target_selected",
            )
            slots.append(
                {
                    "slot_id": "t024-" + ident,
                    "source_id": ident,
                    "candidate_key": row["key_sha256"],
                    "tool": tool,
                    "target_id": record["id"],
                    "archived_name": record.get("name"),
                    "archived_type": record.get("type"),
                }
            )
    require(
        len(slots) == 50 and len({s["source_id"] for s in slots}) == 50,
        "slot_membership",
    )
    return slots


def build_spec(slot, read_result):
    """Only current public read results and frozen identity enter the builder."""
    tool = slot["tool"]
    _, read, collection, field = FAMILIES[tool]
    require(read_result.get("ok") is True, "read_rejected")
    records = read_result.get(collection)
    require(
        isinstance(records, list) and all(isinstance(r, dict) for r in records),
        "missing_collection",
    )
    matching = [r for r in records if equal(r.get("id"), slot["target_id"])]
    require(len(matching) == 1, "missing_or_duplicate_id")
    original = copy.deepcopy(matching[0])
    name = original.get("name")
    require(isinstance(name, str) and bool(name.strip()), "missing_name")
    require(
        equal(name, slot["archived_name"])
        and equal(original.get("type"), slot["archived_type"]),
        "archive_identity_changed",
    )
    appropriate = [r for r in records if equal(r.get("type"), original.get("type"))]
    require(sum(equal(r.get("name"), name) for r in appropriate) == 1, "ambiguous_name")
    expected = copy.deepcopy(original)
    args = {field: original["id"]}
    if tool == "smart_home.light_set":
        require(original.get("type") == "light", "not_light")
        before = original.get("state", {}).get("power")
        require(before in ("on", "off"), "invalid_power")
        after = "off" if before == "on" else "on"
        expected["state"]["power"] = args["power"] = after
        effect, template = ["state", "power"], "light_" + after
    elif tool == "door_lock.set_lock":
        before = original.get("locked")
        require(type(before) is bool, "invalid_locked")
        after = not before
        expected["locked"] = args["locked"] = after
        effect, template = ["locked"], "lock_" + str(after).lower()
    elif tool == "household_chores.assign":
        before = original.get("assignee")
        members = read_result.get("members")
        require(isinstance(members, list), "missing_members")
        choices = {
            m
            for m in members
            if isinstance(m, str) and m.strip() and not equal(m, before)
        }
        require(bool(choices), "no_different_member")
        after = min(
            choices,
            key=lambda m: (rank("t024-assignee:" + slot["source_id"] + ":" + m), m),
        )
        expected["assignee"] = args["assignee"] = after
        effect, template = ["assignee"], "chore"
    else:
        before = original.get("status")
        require(before == "active", "subscription_not_active")
        after = "cancelled"
        expected["status"] = after
        effect, template = ["status"], "subscription"
    return {
        "slot": copy.deepcopy(slot),
        "selector": {"name": name, "type": original.get("type")},
        "original": original,
        "expected": expected,
        "effect": {"path": effect, "before": before, "after": after},
        "read": {"name": read, "arguments": {}},
        "write": {"name": tool, "arguments": args},
        "template": template,
    }


def render_request(spec):
    quote = lambda value: json.dumps(value, ensure_ascii=False)
    return TEMPLATES[spec["template"]].format(
        name=quote(spec["selector"]["name"]),
        assignee=quote(spec["effect"]["after"]),
    )


def verify_execution(spec_text, read_result, write_result, calls, hashes):
    """Verify a sealed pre-write specification without a second environment."""
    spec = json.loads(spec_text)
    require(equal(calls, [spec["read"], spec["write"]]), "actual_call_log")
    require(read_result.get("ok") is True, "read_rejected")
    require(
        write_result.get("ok") is True and write_result.get("done") is not False,
        "write_not_done",
    )
    require(hashes[0] == hashes[1], "read_changed_state")
    require(hashes[1] != hashes[2], "state_noop")
    require(all(isinstance(h, str) and h for h in hashes), "missing_hash")
    require(not equal(spec["effect"]["before"], spec["effect"]["after"]), "effect_noop")
    # Recompute the declared single-field effect independently from the stored expected item.
    expected = copy.deepcopy(spec["original"])
    parent = expected
    for key in spec["effect"]["path"][:-1]:
        parent = parent[key]
    field = spec["effect"]["path"][-1]
    require(equal(parent[field], spec["effect"]["before"]), "wrong_before")
    parent[field] = spec["effect"]["after"]
    require(equal(spec["expected"], expected), "spec_unrelated_change")
    require(equal(write_result.get("item"), expected), "wrong_returned_effect")
    # Read evidence itself must still be the immutable original observation.
    collection = FAMILIES[spec["slot"]["tool"]][2]
    found = [
        r for r in read_result[collection] if equal(r.get("id"), spec["original"]["id"])
    ]
    require(
        len(found) == 1 and equal(found[0], spec["original"]), "observation_mutated"
    )
    return True


def execute_slot(slot, context, factory, seal):
    started = time.monotonic()
    row = {
        "slot_id": slot["slot_id"],
        "source_id": slot["source_id"],
        "candidate_key": slot["candidate_key"],
        "ok": False,
    }
    env = None
    try:
        env = factory(slot["source_id"])
        allowed = {
            name for app in context["installed_apps"].values() for name in app["tools"]
        }
        read = {"name": FAMILIES[slot["tool"]][1], "arguments": {}}
        require({read["name"], slot["tool"]} <= allowed, "tool_not_installed")
        require(env.get_tool_calls() == [], "nonempty_initial_calls")
        row["hash_before"] = env.get_state_hash()
        require(
            env.validate(read["name"], read["arguments"]).get("ok") is True,
            "invalid_read",
        )
        observed = copy.deepcopy(
            env.call(read["name"], copy.deepcopy(read["arguments"]))
        )
        row["read_result"] = observed
        row["hash_after_read"] = env.get_state_hash()
        require(row["hash_before"] == row["hash_after_read"], "read_changed_state")
        spec = build_spec(slot, observed)
        write = spec["write"]
        require(
            env.validate(write["name"], write["arguments"]).get("ok") is True,
            "invalid_write",
        )
        spec_text = canonical(spec)
        request = render_request(spec)
        require(str(slot["target_id"]) not in request, "id_in_request")
        task = {"context": copy.deepcopy(context), "history": [], "request": request}
        sealed = {"spec": spec, "spec_sha256": rank(spec_text), "task": task}
        seal(copy.deepcopy(sealed))
        row["sealed"] = sealed
        row["write_result"] = copy.deepcopy(
            env.call(write["name"], copy.deepcopy(write["arguments"]))
        )
        row["hash_after_write"] = env.get_state_hash()
        row["actual_calls"] = copy.deepcopy(env.get_tool_calls())
        verify_execution(
            spec_text,
            observed,
            row["write_result"],
            row["actual_calls"],
            [row[k] for k in ("hash_before", "hash_after_read", "hash_after_write")],
        )
        row["ok"] = True
    except (ValueError, TypeError, KeyError, RuntimeError, OSError) as error:
        row["failure"] = {"type": type(error).__name__, "reason": str(error)[:400]}
    finally:
        if env is not None:
            row["actual_calls"] = copy.deepcopy(env.get_tool_calls())
            row["final_hash"] = env.get_state_hash()
        row["elapsed_seconds"] = time.monotonic() - started
    return row


def prepare(args):
    """Project archived metadata; no simulator is constructed in preparation."""
    require(digest(args.inventory) == INVENTORY_SHA, "inventory_hash")
    contract = Path(args.contract).read_text()
    require(
        all("`" + template + "`" in contract for template in TEMPLATES.values()),
        "template_contract_changed",
    )
    eligibility = json.loads(Path(args.eligibility).read_text())
    require(
        eligibility["input_sha256"][args.archive] == digest(args.archive),
        "archive_provenance_changed",
    )
    slots = select_slots(
        json.loads(Path(args.inventory).read_text()), set(eligibility["source_ids"])
    )
    contexts, selected = {}, {s["source_id"] for s in slots}
    with Path(args.archive).open() as stream:
        for line in stream:
            row = json.loads(line)
            if row["id"] in selected:
                context = row["item"]["context"]
                require(
                    set(context)
                    <= {
                        "current_time",
                        "timezone",
                        "location",
                        "user_profile",
                        "installed_apps",
                    },
                    "unfiltered_context",
                )
                require(
                    all(
                        set(v) == {"tools"} for v in context["installed_apps"].values()
                    ),
                    "unfiltered_app",
                )
                contexts[row["id"]] = context
    require(set(contexts) == selected, "missing_context")
    root = Path(args.output)
    freeze = root / "frozen"
    freeze.mkdir(exist_ok=False)
    write_new(freeze / "selection.json", slots)
    write_new(freeze / "contexts.json", contexts)
    write_new(freeze / "templates.json", TEMPLATES)
    source = [
        Path(__file__).resolve().relative_to(Path.cwd().resolve()),
        Path("src/lifemate/data.py"),
        Path("tests/test_v13_effect_pilot.py"),
    ]
    pins = {
        str(p): digest(p)
        for p in source
        + [
            Path(args.inventory),
            Path(args.eligibility),
            Path(args.archive),
            Path(args.contract),
            Path(args.ticket),
        ]
    }
    runtime_root = Path(args.data_root) / "train"
    runtime_pins = {
        str(p.relative_to(runtime_root)): digest(p)
        for p in (runtime_root / "zaic_tools").rglob("*.py")
    }
    runtime_pins["train_tools_catalog.json"] = digest(
        runtime_root / "train_tools_catalog.json"
    )
    for p in source:
        dest = freeze / p.name
        with dest.open("xb") as stream:
            stream.write(p.read_bytes())
    write_new(
        root / "plan.json",
        {
            "ticket": "T-024",
            "input_sha256": pins,
            "execution_source_sha256": {
                str(p): digest(p)
                for p in source + [Path(args.contract), Path(args.ticket)]
            },
            "runtime_sha256": runtime_pins,
            "frozen_sha256": {str(p): digest(p) for p in freeze.iterdir()},
            "denominator": 50,
            "allocation": {k: v[0] for k, v in FAMILIES.items()},
            "novelty": "All same-source original current gold calls; report exact action arguments, tool/ref/typed-ID binding, and exact tool sequence separately. No label input to execute.",
        },
    )


def run(args):
    from lifemate.data import load_runtime

    root = Path(args.output)
    plan = json.loads((root / "plan.json").read_text())
    for p, expected in {
        **plan["execution_source_sha256"],
        **plan["frozen_sha256"],
    }.items():
        require(digest(p) == expected, "changed_input:" + p)
    for p, expected in plan["runtime_sha256"].items():
        require(
            digest(Path(args.data_root) / "train" / p) == expected,
            "changed_runtime:" + p,
        )
    readiness = json.loads((root / "readiness.json").read_text())
    require(
        readiness["passed"] is True
        and readiness["plan_sha256"] == digest(root / "plan.json"),
        "readiness_not_passed",
    )
    for p, expected in readiness["receipt_sha256"].items():
        require(digest(p) == expected, "changed_readiness")
    slots = json.loads((root / "frozen/selection.json").read_text())
    contexts = json.loads((root / "frozen/contexts.json").read_text())
    require(len(slots) == 50, "slot_count")
    execution = root / "run"
    execution.mkdir(exist_ok=False)
    (execution / "sealed").mkdir()
    runtime = load_runtime(args.data_root, "train")
    with (execution / "journal.jsonl").open("x") as journal:
        for slot in slots:
            row = execute_slot(
                slot,
                contexts[slot["source_id"]],
                lambda sid: runtime.ToolEnv("train", sid, root=args.data_root),
                lambda value, slot=slot: write_new(
                    execution / "sealed" / (slot["slot_id"] + ".json"), value
                ),
            )
            journal.write(canonical(row) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
    write_new(
        execution / "complete.json",
        {
            "slots": 50,
            "journal_sha256": digest(execution / "journal.jsonl"),
            "plan_sha256": digest(root / "plan.json"),
        },
    )


def summarize(args):
    """Offline label comparator; cannot feed task construction or tool calls."""
    root = Path(args.output)
    plan = json.loads((root / "plan.json").read_text())
    require(
        plan["input_sha256"][args.archive] == digest(args.archive), "archive_changed"
    )
    journal = root / "run/journal.jsonl"
    require(
        json.loads((root / "run/complete.json").read_text())["journal_sha256"]
        == digest(journal),
        "incomplete_journal",
    )
    rows = [json.loads(line) for line in journal.read_text().splitlines()]
    selection = json.loads((root / "frozen/selection.json").read_text())
    require(
        [r["slot_id"] for r in rows] == [s["slot_id"] for s in selection],
        "changed_slot_order",
    )
    ids = {r["source_id"] for r in rows}
    gold = {}
    with Path(args.archive).open() as stream:
        for line in stream:
            row = json.loads(line)
            if row["id"] in ids:
                gold[row["id"]] = [step["action"] for step in row["steps"]]
    accepted = [r for r in rows if r["ok"]]
    novelty = []
    for row in accepted:
        spec = row["sealed"]["spec"]
        action = spec["write"]
        field = FAMILIES[action["name"]][3]
        original = gold[row["source_id"]]
        novelty.append(
            {
                "slot_id": row["slot_id"],
                "source_id": row["source_id"],
                "action_arguments_novel": not any(equal(action, a) for a in original),
                "target_binding_novel": not any(
                    a["name"] == action["name"]
                    and equal(a["arguments"].get(field), action["arguments"][field])
                    for a in original
                ),
                "exact_tool_sequence_novel": [a["name"] for a in row["actual_calls"]]
                != [a["name"] for a in original],
            }
        )
    audit = sorted(
        accepted, key=lambda r: (rank("t024-audit:" + r["slot_id"]), r["slot_id"])
    )[:20]
    apps = Counter(r["sealed"]["spec"]["write"]["name"].split(".")[0] for r in accepted)
    novel_bindings = sum(n["target_binding_novel"] for n in novelty)
    write_new(root / "novelty.json", novelty)
    write_new(root / "audit20.json", audit)
    write_new(
        root / "report.json",
        {
            "ticket": "T-024",
            "attempted": len(rows),
            "denominator": 50,
            "verified": len(accepted),
            "sources": len({r["source_id"] for r in accepted}),
            "apps": apps,
            "changed_effects": len(accepted),
            "novel_target_bindings": novel_bindings,
            "novel_action_arguments": sum(n["action_arguments_novel"] for n in novelty),
            "novel_tool_sequences": sum(
                n["exact_tool_sequence_novel"] for n in novelty
            ),
            "failures": Counter(r["failure"]["reason"] for r in rows if not r["ok"]),
            "automatic_gate": len(accepted) >= 40
            and len(apps) >= 3
            and novel_bindings >= 35,
            "audit_slots": [r["slot_id"] for r in audit],
            "audit_pending": True,
            "elapsed_seconds": sum(r["elapsed_seconds"] for r in rows),
            "artifact_bytes_before_report": sum(
                p.stat().st_size for p in root.rglob("*") if p.is_file()
            ),
            "receipt_sha256": {
                str(p): digest(p)
                for p in [
                    root / "plan.json",
                    root / "readiness.json",
                    journal,
                    root / "run/complete.json",
                    root / "novelty.json",
                    root / "audit20.json",
                ]
            },
            "limitations": [
                "Fixed explicit templates only; no model/teacher or general semantic reasoning result",
                "Returned item and state hash under pinned runtime, not proof of arbitrary hidden side effects",
                "No scale, student data, training, upload or BEST authority",
            ],
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "run", "summarize"))
    parser.add_argument("--output", required=True)
    parser.add_argument("--data-root", default=os.environ.get("LIFEMATE_DATA_ROOT"))
    parser.add_argument(
        "--inventory", default="outputs/v13-arch/t023-opportunity-01/candidates.json"
    )
    parser.add_argument(
        "--eligibility", default="outputs/v13-arch/t023-opportunity-01/plan.json"
    )
    parser.add_argument("--archive", default="outputs/p4-g3-gold-01/replay.jsonl")
    parser.add_argument("--contract", default="outputs/handoff/v13/T-024-EXECUTION.md")
    parser.add_argument("--ticket", default="outputs/handoff/v13/tickets/T-024.json")
    args = parser.parse_args()
    {"prepare": prepare, "run": run, "summarize": summarize}[args.mode](args)


if __name__ == "__main__":
    main()
