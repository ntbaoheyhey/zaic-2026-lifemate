"""Typed U2/U11 fixtures from reviewed templates, catalog and runtime code only.

No competition examples are accepted by this API. Gold actions are constructed
by program; execution proves feasibility, while a separate manual audit judges
intent and naturalness. Generated state/contracts never enter model messages.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from v19_synthetic import (
    APPS,
    call,
    canonical,
    digest,
    invented_tasks,
    load_runtime,
    save,
    verify,
    visible_messages,
)


def annotate_visible_missing(task):
    """Caller must establish that the request/history already lacks a choice.

    This is a gold-authoring operation, not an inference-time heuristic. It is
    applicable to the reviewed explicit-missing slots in the legacy44 templates.
    """
    actions = task["reference_calls"]
    if actions[-1]["name"] != "sys.ask_missing_info":
        raise ValueError("Expected a terminal clarification")
    task["clarification_contract"] = {
        "basis": "visible_missing",
        "ask": copy.deepcopy(actions[-1]["arguments"]),
        "optional_read_indices": list(range(len(actions) - 1)),
    }


def blueprints(catalog):
    """44 existing typed templates plus six retrieval-dependent ambiguities."""
    tasks = invented_tasks(catalog)
    specs = {t["name"]: t for a in catalog["apps"] for t in a["tools"]}
    reads = {name for name, spec in specs.items() if spec.get("kind") == "read"}
    for i, task in enumerate(tasks):
        task["template_id"] = f"u2-{task['app']}-{i % 4}"
        if task["reference_calls"][-1]["name"] == "sys.ask_missing_info":
            annotate_visible_missing(task)
            # A known missing preference needs no speculative retrieval target.
            task["reference_calls"] = task["reference_calls"][-1:]
            task["clarification_contract"]["optional_read_indices"] = []
            request = task["visible_input"]["request"]
            for clause in (
                ", hãy hỏi lại số lượng",
                ", hãy hỏi lại",
                "; hãy hỏi lại",
                "; hỏi tôi món cần lưu",
                " nên hãy hỏi số lượng",
            ):
                request = request.replace(clause, "")
            task["visible_input"]["request"] = request.replace(
                "; hỏi lại vì tôi chưa nói số tiền", "; tôi chưa quyết định số tiền"
            )
    # Reserved is not active: keep the generated state and request consistent.
    tasks[9]["visible_input"]["request"] = (
        "Xem các phiên đỗ xe và kết thúc phiên đã đặt duy nhất."
    )
    for app in (
        "recipes",
        "parking",
        "pantry",
        "ecommerce",
        "event_tickets",
        "habit_tracker",
    ):
        source = next(t for t in tasks if t["app"] == app)
        if app == "recipes":
            source = tasks[5]
        task = copy.deepcopy(source)
        write = next(c for c in task["reference_calls"] if c["name"] not in reads)
        properties = specs[write["name"]]["parameters"]["properties"]
        key = next(k for k, spec in properties.items() if spec.get("x-ref"))
        field = properties[key]["x-ref"].split(".")[1]
        records = task["initial_state"][app][field]
        record = next(r for r in records if r["id"] == write["arguments"][key])
        extra = copy.deepcopy(record)
        extra["id"] += "-ambiguous"
        records.append(extra)
        prefix = task["reference_calls"][:1]
        if app == "recipes":
            task["visible_input"]["request"] = "Lưu công thức súp nấm rơm giúp tôi."
            write = call("recipes.save", recipe_id=record["id"])
        ask = call("sys.ask_missing_info", tool_name=write["name"], params=[key])
        task["reference_calls"] = prefix + [ask]
        task["template_id"] = f"u2-{app}-ambiguous"
        task["clarification_contract"] = {
            "basis": "retrieved_ambiguity",
            "ask": copy.deepcopy(ask["arguments"]),
            "optional_read_indices": [],
        }
        tasks.append(task)
    assert len(tasks) == 50
    return tasks


ENTITY_POOLS = {
    "yến mạch tím": ("ngũ cốc hạt sen", "bột đậu đen", "hạt chia trắng", "gạo lứt đỏ"),
    "sữa hạnh nhân": ("sữa óc chó", "sữa yến mạch", "sữa đậu xanh", "sữa hạt điều"),
    "cháo đậu xanh": ("cháo hạt sen", "cháo bí đỏ", "cháo đậu đỏ", "cháo nấm hương"),
    "súp nấm rơm": ("súp bắp ngọt", "súp khoai tây", "súp cà rốt", "súp đậu Hà Lan"),
    "Hoa Cau": ("Ngọc Lan", "Thanh Trúc", "Hải Đường", "Mộc Miên"),
    "Bến Sen": ("Bến Trúc", "Bến Cúc", "Bến Mai", "Bến Đào"),
    "Vườn Đào": ("Vườn Mận", "Vườn Cau", "Vườn Nhãn", "Vườn Vải"),
    "Cầu Tre": ("Cầu Sậy", "Cầu Tràm", "Cầu Lau", "Cầu Dừa"),
    "mì gạo": ("bún khô", "miến dong", "nui gạo", "phở khô"),
    "đậu đỏ": ("đậu trắng", "đậu đen", "đậu xanh", "đậu lăng"),
    "bình giữ nhiệt xanh": (
        "bình nước tím",
        "bình giữ nhiệt đỏ",
        "bình nước xanh lá",
        "bình giữ nhiệt cam",
    ),
    "Đêm Sáo Trúc": ("Đêm Đàn Tranh", "Đêm Vĩ Cầm", "Đêm Dương Cầm", "Đêm Ghi Ta"),
    "Kịch Mùa Hạ": ("Kịch Mùa Thu", "Kịch Mùa Đông", "Kịch Mùa Xuân", "Kịch Bình Minh"),
    "tập sáo": ("tập đàn", "tập hát", "tập vẽ", "tập yoga"),
    "đọc thơ": ("đọc sách", "đọc truyện", "viết nhật ký", "học từ mới"),
}


def instantiate(template, purpose, index):
    task = copy.deepcopy(template)
    sid = f"{purpose}-{index:04d}-{task['app']}"
    # Configured entity slots and opaque IDs are disjoint across the two sets.
    # Shared fixed constants remain a limitation, recorded in the report.
    offset = 1 if purpose == "u11" else 0
    replacements = {
        old: choices[
            0 if purpose == "u2scale" else (index // 50 + offset) % len(choices)
        ]
        for old, choices in ENTITY_POOLS.items()
    }
    # Single-pass replacement avoids recursive entity collisions (e.g. bean names).
    pattern = re.compile(
        "|".join(re.escape(s) for s in sorted(replacements, key=len, reverse=True))
    )

    def convert(value):
        if isinstance(value, str):
            if value.startswith("fixture-"):
                return sid + "-" + value
            return pattern.sub(lambda m: replacements[m.group()], value)
        if isinstance(value, list):
            return [convert(v) for v in value]
        if isinstance(value, dict):
            return {k: convert(v) for k, v in value.items()}
        return value

    task = convert(task)
    task["id"] = sid
    task["purpose"] = "heldout_never_train" if purpose == "u11" else "pilot"
    if task["app"] == "recipes":
        for recipe in task["initial_state"]["recipes"]["recipes"]:
            # Changing the dish name must also change its defining ingredient.
            recipe["ingredients"][0]["name"] = recipe["name"].split(" ", 1)[1]
    if purpose == "u11":
        # The held-out panel also changes fixed date/amount/text fixtures; a
        # polite prefix alone would leave identical translation/top-up examples.
        heldout_values = {
            "2026-08-17": "2026-09-07",
            "2026-08-18": "2026-09-08",
            "2026-08-19": "2026-09-09",
            "2026-08-20": "2026-09-10",
            "19/8/2026": "9/9/2026",
            "20/8/2026": "10/9/2026",
            "60000": "85000",
            "SYN": "HLD",
            "Chúc một ngày an lành": "Chúc một buổi tối an lành",
            "Have a peaceful day": "Have a peaceful evening",
            "Hẹn gặp bên hồ": "Hẹn gặp ở công viên",
            "Rendez-vous au lac": "Rendez-vous au parc",
            "Tôi thích mưa mùa hè": "Tôi thích tuyết mùa đông",
            "夏の雨が好きです": "冬の雪が好きです",
            "Gió ngoài hiên": "Nắng trong vườn",
        }

        def heldout_convert(value):
            if isinstance(value, str):
                for old, new in heldout_values.items():
                    value = value.replace(old, new)
                return value
            if type(value) is int and value == 60000:
                return 85000
            if isinstance(value, list):
                return [heldout_convert(v) for v in value]
            if isinstance(value, dict):
                return {
                    heldout_convert(k): heldout_convert(v) for k, v in value.items()
                }
            return value

        task = heldout_convert(task)
        task["visible_input"]["request"] = (
            "Nhờ bạn giúp việc này: ",
            "Giúp tôi nhé: ",
            "Làm giúp mình việc sau: ",
        )[index // 50] + task["visible_input"]["request"]
    return task


def diversified(template, index):
    """Vary requested values and invented dates consistently, before execution."""
    task = instantiate(template, "u2scale", index)
    block = index // 50
    quantities = {}
    for action in task["reference_calls"]:
        for key, value in action["arguments"].items():
            if key in {"quantity", "seats", "hours", "amount"} and type(value) is int:
                quantities[value] = value + (block % 3 + 1) * (
                    10000 if key == "amount" else 1
                )
    request = task["visible_input"]["request"]
    if quantities:
        number_pattern = re.compile(
            r"(?<!\d)(?:" + "|".join(map(str, quantities)) + r")(?!\d)"
        )
        request = number_pattern.sub(lambda m: str(quantities[int(m.group())]), request)
    task["visible_input"]["request"] = request
    for action in task["reference_calls"]:
        for key, value in list(action["arguments"].items()):
            if key in {"quantity", "seats", "hours", "amount"} and type(value) is int:
                action["arguments"][key] = quantities[value]
    replacements = {"SYN": f"GEN{block:02d}"}
    for day in range(17, 21):
        new = date(2026, 5, 1) + timedelta(days=block + day - 18)
        replacements[f"2026-08-{day}"] = new.isoformat()
        replacements[f"{day}/8/2026"] = f"{new.day}/{new.month}/{new.year}"

    def convert(value):
        if isinstance(value, str):
            for old, new in replacements.items():
                value = value.replace(old, new)
            return value
        if isinstance(value, list):
            return [convert(v) for v in value]
        if isinstance(value, dict):
            return {convert(k): convert(v) for k, v in value.items()}
        return value

    task = convert(task)
    task["purpose"] = "verified_scale_candidate"
    task["source_apps"] = [task["app"]]
    return task


def compose(first, second):
    """Two independent app goals; preserve the sole terminal ask, if present."""
    if (
        first["app"] == second["app"]
        or first["reference_calls"][-1]["name"] == "sys.ask_missing_info"
    ):
        raise ValueError("Composition needs different apps and a completed first goal")
    task = copy.deepcopy(first)
    task["template_id"] += "+" + second["template_id"]
    task["source_apps"] += second["source_apps"]
    task["visible_input"]["request"] += " Sau đó, " + second["visible_input"]["request"]
    task["visible_input"]["context"]["installed_apps"].update(
        second["visible_input"]["context"]["installed_apps"]
    )
    task["initial_state"].update(
        {
            k: copy.deepcopy(v)
            for k, v in second["initial_state"].items()
            if k != "_meta"
        }
    )
    task["initial_state"]["_meta"]["tools"] += second["initial_state"]["_meta"]["tools"]
    task["reference_calls"] += copy.deepcopy(second["reference_calls"])
    if "clarification_contract" in second:
        task["clarification_contract"] = copy.deepcopy(second["clarification_contract"])
    return task


def scenario_hash(task):
    """Detect copied scenarios independent of generated task/record namespaces."""
    value = canonical(
        {k: task[k] for k in ("visible_input", "initial_state", "reference_calls")}
    )
    value = re.sub(r"u(?:2pilot|2scale|11)-\d{4}-[a-z_]+-fixture-", "fixture-", value)
    for prefix in (
        "Nhờ bạn giúp việc này: ",
        "Giúp tôi nhé: ",
        "Làm giúp mình việc sau: ",
    ):
        value = value.replace(prefix, "")
    return hashlib.sha256(value.encode()).hexdigest()


def build(catalog_path, runtime_path, output, purpose, *, heldout=None, count=None):
    if purpose not in {"u2pilot", "u11", "u2scale"}:
        raise ValueError("Unknown program-task purpose")
    forbidden = set()
    if purpose == "u2scale":
        count = 1900 if count is None else count
        if type(count) is not int or not 1 <= count <= 1900 or heldout is None:
            raise ValueError(
                "Scale requires a frozen heldout panel and at most1900 tasks"
            )
        heldout = Path(heldout)
        frozen = json.loads((heldout / "freeze.json").read_text())
        if digest(heldout / "tasks.json") != frozen["sha256"]["tasks.json"]:
            raise ValueError("Heldout task manifest changed")
        forbidden = {
            scenario_hash(t) for t in json.loads((heldout / "tasks.json").read_text())
        }
    elif count is not None:
        raise ValueError("Pilot and heldout counts are fixed")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    catalog = json.loads(Path(catalog_path).read_text())
    catalog = {
        "apps": [
            a
            for a in catalog["apps"]
            if any(t["name"].split(".")[0] in {*APPS, "sys"} for t in a["tools"])
        ]
    }
    runtime = load_runtime(runtime_path)
    if purpose != "u2scale":
        count = 50 if purpose == "u2pilot" else 120
    templates = blueprints(catalog)
    tasks, outcomes = [], []
    for index in range(count):
        if purpose == "u2scale":
            task = diversified(templates[index % 50], index)
            if (
                index % 3 == 0
                and task["reference_calls"][-1]["name"] != "sys.ask_missing_info"
            ):
                partner = (index * 7 + 13 + index // 50) % 50
                while templates[partner]["app"] == task["app"]:
                    partner = (partner + 1) % 50
                task = compose(task, diversified(templates[partner], index))
            if scenario_hash(task) in forbidden:
                raise ValueError("Training scenario overlaps frozen U11")
        else:
            task = instantiate(templates[index % 50], purpose, index)
        visible_messages(task)
        env = runtime.Session(task["id"], copy.deepcopy(task["initial_state"]), catalog)
        observations = []
        for action in task["reference_calls"]:
            checked = env.validate(action["name"], action["arguments"])
            if not checked["ok"]:
                raise ValueError(f"Invalid typed action: {task['id']}: {checked}")
            result = env.call(action["name"], copy.deepcopy(action["arguments"]))
            if not result.get("ok") or result.get("done") is False:
                raise ValueError(f"Infeasible task: {task['id']}: {result}")
            observations.append(
                {"action": copy.deepcopy(action), "result": copy.deepcopy(result)}
            )
        task["reference_results"] = [s["result"] for s in observations]
        task["reference_hash"] = env.get_state_hash()
        outcome = {
            "id": task["id"],
            "app": task["app"],
            "completed": True,
            "failure": None,
            "actual_calls": env.get_tool_calls(),
            "state_hash": env.get_state_hash(),
            "observations": observations,
            "generations": [
                "<tool_call>" + canonical(c) + "</tool_call>"
                for c in env.get_tool_calls()
            ]
            + ["Đã xong."],
        }
        if not verify(task, outcome, catalog)["accepted"]:
            raise ValueError("Program gold failed semantic contract: " + task["id"])
        tasks.append(task)
        outcomes.append(outcome)
    save(output / "tasks.json", tasks)
    save(output / "outcomes.json", outcomes)
    save(output / "catalog.json", catalog)
    selected = sorted(
        tasks, key=lambda t: hashlib.sha256(t["id"].encode()).hexdigest()
    )[:20]
    save(output / "audit-selection.json", [t["id"] for t in selected])
    report = {
        "purpose": purpose,
        "tasks": count,
        "execution_pass": count,
        "apps": dict(Counter(t["app"] for t in tasks)),
        "clarification_basis": dict(
            Counter(
                t.get("clarification_contract", {}).get("basis", "act") for t in tasks
            )
        ),
        "call_lengths": dict(Counter(len(t["reference_calls"]) for t in tasks)),
        "templates": len({t["template_id"] for t in tasks}),
        "cross_app_tasks": sum(
            len(t.get("source_apps", [t["app"]])) > 1 for t in tasks
        ),
        "scenario_hashes": len({scenario_hash(t) for t in tasks}),
        "input_policy": "catalog/code and program-invented fixtures only; no public examples",
        "catalog_sha256": digest(catalog_path),
        "runtime_sha256": {
            str(p.relative_to(runtime_path)): digest(p)
            for p in sorted(Path(runtime_path).rglob("*.py"))
        },
        "tasks_sha256": digest(output / "tasks.json"),
        "outcomes_sha256": digest(output / "outcomes.json"),
        "manual_audit_pass": None,
        "model_run": False,
        "limitation": "U11 shares semantic template families with pilot; entity/instance separation is not evidence of ranking validity.",
    }
    save(output / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--purpose", choices=("u2pilot", "u11", "u2scale"), required=True
    )
    parser.add_argument("--heldout", type=Path)
    parser.add_argument("--count", type=int)
    args = parser.parse_args()
    print(
        canonical(
            build(
                args.catalog,
                args.runtime,
                args.output,
                args.purpose,
                heldout=args.heldout,
                count=args.count,
            )
        )
    )


if __name__ == "__main__":
    main()


def spoken_task(
    catalog,
    banks,
    app,
    family,
    sid,
    seed,
    templates=None,
    paired=False,
    target_tool=None,
):
    """C13 wording/behaviour extension; retain U2's fixture source and solver boundary."""
    from c_synth_scenarios import make_row

    return make_row(
        catalog,
        banks,
        app,
        family,
        sid,
        seed,
        templates,
        paired=paired,
        target_tool=target_tool,
    )
