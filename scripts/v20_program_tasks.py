"""V20 exact program tasks from kit code and schemas, with frozen-family exclusion.

Invented fixtures only: the generator accepts catalog/code paths, never examples.
Each new batch stays in quarantine until its hash-selected manual audit passes.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from v19_program_tasks import blueprints, diversified
from v19_synthetic import (
    canonical,
    digest,
    load_runtime,
    save,
    verify,
    visible_messages,
)


def call(tool_name, /, **arguments):
    return {"name": tool_name, "arguments": arguments}


def task(catalog, app, family, state, request, actions, index):
    tools = [
        t["name"]
        for a in catalog["apps"]
        for t in a["tools"]
        if t["name"].startswith(app + ".")
    ]
    if not tools:
        raise ValueError("Unknown app")
    return {
        "id": f"v20-{family}-{index:05d}",
        "app": app,
        "template_id": f"v20-{app}-{family}",
        "source_apps": [app],
        "purpose": "quarantined_program_candidate",
        "visible_input": {
            "context": {
                "current_time": "2026-08-01T08:00:00+07:00",
                "timezone": "Asia/Ho_Chi_Minh",
                "installed_apps": {app: {"tools": tools}},
                "user_profile": {"city": "Huế"},
            },
            "history": [],
            "request": request,
        },
        "initial_state": {
            "_meta": {
                "tools": list(tools),
                "current_time": "2026-08-01T08:00:00+07:00",
                "city": "Huế",
            },
            app: state,
        },
        "reference_calls": actions,
    }


def train_blueprints(catalog, index):
    """One substantive recipe per train app, plus missing-slot/conditional cases."""
    n = index + 1
    number = 10000 * (2 + index % 43)
    title = ["Mây Trắng", "Trăng Non", "Nắng Mai", "Gió Thu", "Sông Xanh"][
        index % 5
    ] + f" {n}"
    person = ["Ngọc Mai", "Thanh Tùng", "Minh Châu", "Quang Hải", "Lan Anh"][index % 5]
    day = (date(2026, 8, 2) + timedelta(days=index % 110)).isoformat()
    past_day = (date(2026, 7, 31) - timedelta(days=index % 110)).isoformat()
    stamp = day + f"T{9 + index % 9:02d}:15:00+07:00"
    phone = f"090{index:07d}"
    ident = f"fixture-v20-{index:05d}"
    tasks = []

    def add(app, state, request, actions, family="main", history=False):
        t = task(catalog, app, family, state, request, actions, index)
        t["history_eligible"] = history
        tasks.append(t)

    def rw(app, collection, item, read, write, args, request, read_args=None):
        add(
            app,
            {collection: [dict(id=ident, **item)]},
            request,
            [
                call(app + "." + read, **(read_args or {})),
                call(app + "." + write, **args),
            ],
            history=True,
        )

    rw(
        "smart_home",
        "devices",
        {"name": title, "type": "light", "room": "bếp", "state": {"power": "off"}},
        "get_status",
        "light_set",
        {"device_id": ident, "power": "on"},
        f"Bật đèn {title}.",
    )
    add(
        "home_security",
        {"mode": "off"},
        "Bật chế độ bảo vệ khi tôi vắng nhà.",
        [call("home_security.arm", mode="away")],
    )
    rw(
        "door_lock",
        "locks",
        {"name": title, "locked": False},
        "list_locks",
        "set_lock",
        {"lock_id": ident, "locked": True},
        f"Khóa cửa {title} lại.",
    )
    add(
        "robot_vacuum",
        {"battery": 80, "rooms": ["bếp", "phòng khách"], "status": "docked"},
        "Cho robot hút bụi toàn bộ nhà.",
        [call("robot_vacuum.start", mode="vacuum")],
    )
    rw(
        "appliances",
        "appliances",
        {
            "name": title,
            "type": "washer",
            "cycles": ["quick", "normal"],
            "state": {"status": "idle"},
        },
        "list",
        "start_cycle",
        {"appliance_id": ident, "cycle": "quick"},
        f"Chạy máy giặt {title} ở chu trình quick.",
    )
    add(
        "home_energy",
        {},
        f"Đặt cảnh báo điện ở mức {n + 100} kWh mỗi tháng.",
        [call("home_energy.set_alert", threshold_kwh=n + 100)],
    )
    add(
        "alarm",
        {"alarms": []},
        f"Tạo báo thức lúc {stamp}, nhãn {title}.",
        [call("alarm.create", time=stamp, label=title)],
    )
    add(
        "reminders",
        {"reminders": []},
        f"Nhắc tôi việc {title} vào {stamp}.",
        [call("reminders.create", content=title, time=stamp)],
    )
    add(
        "calendar",
        {"events": []},
        f"Tạo lịch {title}, bắt đầu {stamp}.",
        [call("calendar.create_event", title=title, start=stamp)],
    )
    add(
        "notes",
        {"notes": []},
        f"Tạo ghi chú có nội dung: {title}.",
        [call("notes.create", content=title)],
    )
    add(
        "tasks",
        {"tasks": []},
        f"Thêm công việc có tên {title}.",
        [call("tasks.add", title=title)],
    )
    rw(
        "contacts",
        "contacts",
        {"name": person, "phone": "0910000000"},
        "search",
        "update",
        {"contact_id": ident, "phone": phone},
        f"Đổi số điện thoại của {person} thành {phone}.",
        {"query": person},
    )
    add(
        "phone",
        {"calls": []},
        f"Gọi số {phone}.",
        [call("phone.call", phone_number=phone)],
    )
    add(
        "sms",
        {"messages": []},
        f"Nhắn đến số {phone} nội dung: {title}.",
        [call("sms.send", phone_number=phone, content=title)],
    )
    rw(
        "chat_ott",
        "chats",
        {"name": title, "participants": [person], "messages": []},
        "list_chats",
        "send_message",
        {"chat_id": ident, "content": "Tôi đã tới nơi"},
        f"Nhắn vào nhóm {title}: Tôi đã tới nơi.",
    )
    add(
        "email",
        {"drafts": []},
        f"Soạn bản nháp gửi team{n}@example.com, tiêu đề {title}, nội dung Tôi sẽ đến đúng giờ.",
        [
            call(
                "email.create_draft",
                to=[f"team{n}@example.com"],
                subject=title,
                body="Tôi sẽ đến đúng giờ",
            )
        ],
    )
    add(
        "video_meeting",
        {"meetings": []},
        f"Tạo cuộc họp {title} lúc {stamp}.",
        [call("video_meeting.create", title=title, start=stamp)],
    )
    add(
        "banking",
        {
            "accounts": [{"id": ident, "name": title, "balance": number * 10}],
            "savings": [],
        },
        f"Mở tiết kiệm {number} đồng kỳ hạn 3 tháng từ tài khoản {title}.",
        [
            call("banking.get_balance"),
            call(
                "banking.open_savings",
                from_account_id=ident,
                amount=number,
                term_months=3,
            ),
        ],
    )
    add(
        "ewallet",
        {"balance": number * 10, "transactions": []},
        f"Nạp {number} đồng điện thoại cho số {phone}.",
        [call("ewallet.topup_mobile", phone=phone, amount=number)],
    )
    add(
        "bill_payment",
        {"autopays": []},
        "Bật tự động thanh toán hóa đơn internet.",
        [call("bill_payment.schedule_autopay", type="internet", enabled=True)],
    )
    add(
        "loyalty",
        {"programs": [{"id": ident, "name": title, "points": n * 10, "rewards": []}]},
        f"Xem điểm thành viên của chương trình {title}.",
        [call("loyalty.get_points", program=title)],
    )
    add(
        "weather",
        {"forecast": [{"location": "Huế", "date": day, "temperature": 28}]},
        f"Dự báo thời tiết Huế ngày {day} thế nào?",
        [call("weather.get_forecast", location="Huế", date=day)],
    )
    add(
        "gold_price",
        {
            "prices": [
                {"type": "sjc", "buy": 80000000 + number, "sell": 81000000 + number}
            ]
        },
        "Xem giá vàng SJC.",
        [call("gold_price.get_price", type="sjc")],
    )
    add(
        "fuel_price",
        {"prices": [{"type": "ron95", "price": 22000 + n}]},
        "Xem giá xăng RON95.",
        [call("fuel_price.get_price", type="ron95")],
    )
    add(
        "lottery",
        {
            "results": [
                {"province": "Huế", "date": past_day, "prizes": {"special": f"{n:06d}"}}
            ]
        },
        f"Xem kết quả xổ số Huế ngày {past_day}.",
        [call("lottery.get_results", province="Huế", date=past_day)],
    )
    add(
        "exchange_rate",
        {"rates": [{"from": "USD", "to": "VND", "rate": 25000}]},
        f"Quy đổi {n + 10} USD ra VND.",
        [
            call(
                "exchange_rate.convert",
                amount=n + 10,
                from_currency="USD",
                to_currency="VND",
            )
        ],
    )
    add(
        "news",
        {"articles": [{"id": ident, "title": title, "content": "Tin văn hóa"}]},
        f"Tìm tin có từ khóa {title}.",
        [call("news.search", query=title)],
    )
    add(
        "calculator",
        {},
        f"Đổi {n + 2} km sang m.",
        [call("calculator.convert_unit", value=n + 2, from_unit="km", to_unit="m")],
    )
    add(
        "maps",
        {},
        f"Tìm đường đi bộ từ {n} đường Hoa Sứ đến {n + 10} đường Ngọc Lan.",
        [
            call(
                "maps.get_route",
                origin=f"{n} đường Hoa Sứ",
                destination=f"{n + 10} đường Ngọc Lan",
                mode="walk",
            )
        ],
    )
    rw(
        "food_delivery",
        "restaurants",
        {
            "name": title,
            "menu": [{"id": ident + "-dish", "name": "Súp bí đỏ", "price": 30000}],
        },
        "list_restaurants",
        "get_menu",
        {"restaurant_id": ident},
        f"Cho tôi xem thực đơn nhà hàng {title}.",
    )
    add(
        "ride_hailing",
        {"rides": []},
        f"Đặt xe máy từ {n} đường Hoa Sứ đến {n + 10} đường Ngọc Lan.",
        [
            call(
                "ride_hailing.book",
                pickup=f"{n} đường Hoa Sứ",
                dropoff=f"{n + 10} đường Ngọc Lan",
                vehicle="bike",
            )
        ],
    )
    add(
        "flights",
        {
            "flights": [
                {"id": ident, "origin": "HUI", "destination": "HAN", "date": day}
            ],
            "bookings": [],
        },
        f"Tìm chuyến bay từ Huế đến Hà Nội ngày {day}, chưa đặt vé.",
        [call("flights.search", origin="Huế", destination="Hà Nội", date=day)],
    )
    add(
        "shopping_list",
        {"items": []},
        f"Thêm {title} vào danh sách mua sắm.",
        [call("shopping_list.add", name=title)],
    )
    add(
        "package_tracking",
        {"pickups": []},
        f"Hẹn bưu tá lấy hàng tại {n} đường Hoa Sứ ngày {day}.",
        [
            call(
                "package_tracking.schedule_pickup",
                address=f"{n} đường Hoa Sứ",
                date=day,
            )
        ],
    )
    rw(
        "music",
        "tracks",
        {"title": title},
        "list_tracks",
        "play",
        {"track_id": ident},
        f"Phát bài {title}.",
    )
    add(
        "tv",
        {"power": "on", "volume": 20},
        f"Đặt âm lượng tivi thành {10 + index % 70}.",
        [call("tv.control", action="volume", volume=10 + index % 70)],
    )
    rw(
        "podcast_radio",
        "shows",
        {"name": title, "host": person, "category": "văn hóa"},
        "search",
        "subscribe",
        {"show_id": ident},
        f"Theo dõi podcast {title}.",
        {"query": title},
    )
    add(
        "medication",
        {"schedules": []},
        f"Thêm nhắc thuốc {title} hàng ngày lúc 08:00.",
        [call("medication.add", name=title, times=["08:00"], days="daily")],
    )
    add(
        "fitness",
        {"workouts": []},
        f"Ghi nhận tôi vừa đi bộ {10 + index % 81} phút.",
        [call("fitness.log_workout", type="walking", minutes=10 + index % 81)],
    )
    rw(
        "learning",
        "courses",
        {"name": title, "enrolled": False},
        "list_courses",
        "enroll",
        {"course_id": ident},
        f"Đăng ký khóa học {title}.",
    )
    rw(
        "bike_rental",
        "bikes",
        {"name": title, "station": "Hoa Sứ", "available": True},
        "find_bikes",
        "reserve",
        {"bike_id": ident},
        f"Giữ chiếc xe đạp {title} ở trạm Hoa Sứ.",
        {"near": "Hoa Sứ"},
    )
    rw(
        "home_automation",
        "rules",
        {
            "title": title,
            "enabled": True,
            "device_id": "fixture-light",
            "action": "off",
            "time": "22:00",
        },
        "list_rules",
        "delete_rule",
        {"rule_id": ident},
        f"Xóa quy tắc hẹn giờ {title}.",
    )
    add(
        "household_chores",
        {"members": [person], "chores": [{"id": ident, "name": title}]},
        f"Giao việc {title} cho {person}.",
        [
            call("household_chores.list_chores"),
            call("household_chores.assign", chore_id=ident, assignee=person),
        ],
    )
    rw(
        "library",
        "books",
        {"title": title, "available": True},
        "search",
        "reserve",
        {"book_id": ident},
        f"Đặt giữ sách {title}.",
        {"query": title},
    )
    rw(
        "subscriptions",
        "subscriptions",
        {"name": title, "status": "active"},
        "list",
        "cancel",
        {"subscription_id": ident},
        f"Hủy gói đăng ký {title}.",
    )

    missing = [
        ("alarm", "alarm.create", ["time"], "Tạo cho tôi một báo thức."),
        ("reminders", "reminders.create", ["time"], f"Nhắc tôi việc {title}."),
        ("calendar", "calendar.create_event", ["start"], f"Tạo lịch {title}."),
        ("video_meeting", "video_meeting.create", ["start"], f"Tạo cuộc họp {title}."),
        (
            "package_tracking",
            "package_tracking.schedule_pickup",
            ["date"],
            f"Hẹn bưu tá lấy hàng tại {n} đường Hoa Sứ.",
        ),
        ("fitness", "fitness.log_workout", ["minutes"], "Ghi nhận tôi vừa đi bộ."),
        (
            "calculator",
            "calculator.convert_unit",
            ["to_unit"],
            f"Đổi {n + 2} km sang đơn vị khác.",
        ),
        (
            "home_energy",
            "home_energy.set_alert",
            ["threshold_kwh"],
            "Đặt ngưỡng cảnh báo điện hàng tháng.",
        ),
    ]
    for app, name, params, request in missing:
        if index % 2:
            request += " Tôi chưa quyết định thông tin còn thiếu."
        action = call("sys.ask_missing_info", tool_name=name, params=params)
        add(app, {}, request, [action], "missing")
        tasks[-1]["clarification_contract"] = {
            "basis": "visible_missing",
            "ask": action["arguments"],
            "optional_read_indices": [],
        }
    for app in ("notes", "calendar", "music"):
        add(
            app,
            {},
            f"Xuất toàn bộ dữ liệu ứng dụng thành tệp Excel tên {title}.",
            [],
            "unsupported-export",
        )
    battery = 80 if index % 2 else 10
    actions = [call("robot_vacuum.get_status")]
    if battery >= 50:
        actions.append(call("robot_vacuum.start", mode="vacuum"))
    add(
        "robot_vacuum",
        {"battery": battery, "rooms": ["bếp"], "status": "docked"},
        "Kiểm tra pin robot; nếu còn ít nhất 50% thì hút bụi cả nhà, còn thấp hơn thì để nguyên.",
        actions,
        "conditional-battery",
    )
    return tasks


def compose(first, second):
    if set(first["source_apps"]) & set(second["source_apps"]):
        raise ValueError("Overlapping app state in composition")
    if (
        first["reference_calls"]
        and first["reference_calls"][-1]["name"] == "sys.ask_missing_info"
    ):
        raise ValueError("Cannot act after terminal ASK")
    result = copy.deepcopy(first)
    result["template_id"] += "+" + second["template_id"]
    result["source_apps"] += second["source_apps"]
    result["visible_input"]["request"] += (
        " Sau đó, " + second["visible_input"]["request"]
    )
    result["visible_input"]["context"]["installed_apps"].update(
        second["visible_input"]["context"]["installed_apps"]
    )
    result["initial_state"].update(
        {
            k: copy.deepcopy(v)
            for k, v in second["initial_state"].items()
            if k != "_meta"
        }
    )
    result["initial_state"]["_meta"]["tools"] += second["initial_state"]["_meta"][
        "tools"
    ]
    result["reference_calls"] += copy.deepcopy(second["reference_calls"])
    if second.get("clarification_contract"):
        result["clarification_contract"] = copy.deepcopy(
            second["clarification_contract"]
        )
        result["clarification_contract"]["optional_read_indices"] = []
    return result


def execute(task, catalog, runtime):
    visible_messages(task)
    env = runtime.Session(task["id"], copy.deepcopy(task["initial_state"]), catalog)
    observations = []
    for action in task["reference_calls"]:
        result = env.call(action["name"], copy.deepcopy(action["arguments"]))
        if not result.get("ok") or result.get("done") is False:
            raise ValueError(
                canonical({"id": task["id"], "action": action, "result": result})
            )
        observations.append({"action": copy.deepcopy(action), "result": result})
    task["reference_results"] = [s["result"] for s in observations]
    task["reference_hash"] = env.get_state_hash()
    outcome = {
        "id": task["id"],
        "completed": True,
        "failure": None,
        "actual_calls": env.get_tool_calls(),
        "state_hash": env.get_state_hash(),
        "observations": observations,
    }
    verdict = verify(task, outcome, catalog)
    if not verdict["accepted"]:
        raise ValueError(canonical({"id": task["id"], **verdict}))
    replay = runtime.Session(task["id"], copy.deepcopy(task["initial_state"]), catalog)
    for step in observations:
        if (
            replay.call(
                step["action"]["name"], copy.deepcopy(step["action"]["arguments"])
            )
            != step["result"]
        ):
            raise ValueError("Observation replay drift")
    if replay.get_state_hash() != outcome["state_hash"]:
        raise ValueError("Final hash replay drift")
    return outcome


def build(catalog_path, runtime_path, heldout, output, panel, count, batch):
    if (
        panel not in {"train45", "unseen11"}
        or type(count) is not int
        or not 1 <= count <= 1000
        or not 1 <= batch <= 8
    ):
        raise ValueError("Require one registered batch of at most 1000")
    output.mkdir(parents=True, exist_ok=False)
    save(
        output / "decision.json",
        {
            "decision": "This can change G2 training eligibility: exact execution, replay hash, family exclusion and a hash-selected 20-row manual audit per batch.",
            "training_eligible": False,
        },
    )
    catalog = json.loads(catalog_path.read_text())
    frozen = json.loads((heldout / "freeze.json").read_text())
    if digest(heldout / "tasks.json") != frozen["sha256"]["tasks.json"]:
        raise ValueError("Frozen heldout bytes changed")
    partition = json.loads((heldout / "family-partition.json").read_text())
    blocked = set(partition["heldout_families"])
    runtime = load_runtime(runtime_path)
    specs = {t["name"]: t for a in catalog["apps"] for t in a["tools"]}
    candidates = (
        train_blueprints(catalog, batch * 1000)
        if panel == "train45"
        else [
            t
            for t in blueprints(catalog)
            if t["template_id"] in partition["train_families"]
        ]
    )
    tasks, outcomes = [], []
    for i in range(count):
        index = batch * 1000 + i
        if panel == "train45":
            choices = train_blueprints(catalog, index)
            current = choices[i % len(choices)]
        else:
            choices = [diversified(t, index) for t in candidates]
            current = choices[i % len(choices)]
        current["id"] = f"v20-g2-{panel}-b{batch:02d}-{i:04d}"
        current.setdefault("source_apps", [current["app"]])
        # Move only a real read into history; it does not change the initial state.
        history = current.pop("history_eligible", False) and i % 4 == 1
        if history and specs[current["reference_calls"][0]["name"]]["kind"] == "read":
            action = current["reference_calls"].pop(0)
            env = runtime.Session(
                current["id"], copy.deepcopy(current["initial_state"]), catalog
            )
            result = env.call(action["name"], action["arguments"])
            assert result.get("ok") and result.get("done") is not False
            current["visible_input"]["history"] = [
                {"role": "user", "text": "Cho tôi xem danh sách liên quan."},
                {
                    "role": "assistant",
                    "text": "Đây là thông tin vừa tra cứu.",
                    "tool_calls": [action],
                    "tool_results": [result],
                },
            ]
            current["template_id"] += "-history"
        if (
            i % 3 == 0
            and not history
            and not (
                current["reference_calls"]
                and current["reference_calls"][-1]["name"] == "sys.ask_missing_info"
            )
        ):
            partner = next(
                t
                for t in choices[(i * 7) % len(choices) :]
                + choices[: (i * 7) % len(choices)]
                if t["app"] != current["app"]
            )
            current = compose(current, partner)
        families = set(current["template_id"].split("+"))
        if families & blocked:
            raise ValueError("Heldout primitive family collision")
        outcome = execute(current, catalog, runtime)
        current["purpose"] = "quarantined_program_candidate"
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
        "panel": panel,
        "batch": batch,
        "tasks": len(tasks),
        "execution_pass": len(tasks),
        "replay_hash_pass": len(tasks),
        "apps": dict(Counter(a for t in tasks for a in t["source_apps"])),
        "primitive_families": sorted(
            {f for t in tasks for f in t["template_id"].split("+")}
        ),
        "heldout_family_collisions": 0,
        "cross_app": sum(len(t["source_apps"]) > 1 for t in tasks),
        "history": sum(bool(t["visible_input"]["history"]) for t in tasks),
        "asks": sum(
            any(c["name"] == "sys.ask_missing_info" for c in t["reference_calls"])
            for t in tasks
        ),
        "no_call": sum(not t["reference_calls"] for t in tasks),
        "unique_requests": len({t["visible_input"]["request"] for t in tasks}),
        "input_policy": "Invented fixtures and kit app code/schemas only; no public examples/audio/states/predictions.",
        "tasks_sha256": digest(output / "tasks.json"),
        "catalog_sha256": digest(catalog_path),
        "heldout_tasks_sha256": digest(heldout / "tasks.json"),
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
    parser.add_argument("--panel", choices=("train45", "unseen11"), required=True)
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--batch", type=int, required=True)
    args = parser.parse_args()
    result = build(
        args.catalog,
        args.runtime,
        args.heldout,
        args.output,
        args.panel,
        args.count,
        args.batch,
    )
    print(
        canonical(
            {
                k: v
                for k, v in result.items()
                if k not in {"runtime_sha256", "primitive_families"}
            }
        )
    )


if __name__ == "__main__":
    main()
