"""User-authorized F-C44 pilot from catalog/code and invented fixtures only.

Preparation accepts a catalog and runtime package, never a dataset root. Generated
states and task contracts are verifier inputs; only visible_input reaches teacher.
The fixed 44 slots include failed attempts. No replacement or automatic scale-up.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

APPS = (
    "grocery",
    "recipes",
    "parking",
    "public_transit",
    "pantry",
    "train_bus_tickets",
    "ecommerce",
    "event_tickets",
    "stocks",
    "translator",
    "habit_tracker",
)
TEACHER = "Qwen/Qwen3-14B"
REVISION = "40c069824f4251a91eefaf281ebe4c544efd3e18"
SYSTEM = """You are a Vietnamese assistant. Execute only the user's request using
the installed tools. Discover record IDs through real tool results before using
them. Never invent an ID or a missing value. If required information cannot be
obtained from the request, visible context or tools, use sys.ask_missing_info with
the exact missing schema parameter names. Inspect each result before dependent
actions. Call one tool at a time using the JSON <tool_call> protocol. When finished,
reply briefly without another tool. Do not expose reasoning or invent success."""
POLICIES = ("original", "grounded")
GROUNDING_POLICY = """
Before requesting missing user information for a named existing record, use the
available search or list tools to identify that record. Ask the user only for
information that these tools cannot retrieve. Do not ask the user for internal IDs.
Read-only requests do not authorize writes. Do not save, book, order or modify
anything unless the user requested that action. Omit optional arguments whose
values are not supplied or unambiguously implied by the request and visible
context. Do not invent an optional time or other preference. Return one next tool
call and wait for its actual result before choosing the following action.
"""


def canonical(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    )


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def call(name, **arguments):
    return {"name": name, "arguments": arguments}


def invented_tasks(catalog):
    """Four preregistered tasks/app; fixture IDs are not present in requests."""
    specs = {t["name"]: t for a in catalog["apps"] for t in a["tools"]}
    tasks = []

    def add(app, state, request, actions):
        index = sum(t["app"] == app for t in tasks)
        tools = [n for n in specs if n.startswith(app + ".")]
        sid = f"fc44-{app}-{index:02d}"
        context = {
            "current_time": "2026-08-18T08:00:00+07:00",
            "timezone": "Asia/Ho_Chi_Minh",
            "installed_apps": {app: {"tools": tools}},
            "user_profile": {"city": "Huế"},
        }
        tasks.append(
            {
                "id": sid,
                "app": app,
                "visible_input": {
                    "context": context,
                    "history": [],
                    "request": request,
                },
                "initial_state": {
                    "_meta": {
                        "tools": tools,
                        "current_time": context["current_time"],
                        "city": "Huế",
                    },
                    app: copy.deepcopy(state),
                },
                "reference_calls": actions,
            }
        )

    def ask(name, *params):
        return call("sys.ask_missing_info", tool_name=name, params=list(params))

    def products(names):
        return [
            {
                "id": f"fixture-p-{i}",
                "name": n,
                "price": 17000 + i * 9000,
                "unit": "hộp",
                "in_stock": True,
            }
            for i, n in enumerate(names)
        ]

    state = {
        "products": products(["yến mạch tím", "sữa hạnh nhân"]),
        "cart": [],
        "orders": [],
    }
    a = "grocery"
    add(
        a,
        state,
        "Mua 2 hộp yến mạch tím, đặt giao đến 18 đường Hoa Sứ.",
        [
            call(a + ".search", query="yến mạch tím"),
            call(a + ".add_to_cart", product_id="fixture-p-0", quantity=2),
            call(a + ".checkout", address="18 đường Hoa Sứ"),
        ],
    )
    add(
        a,
        state,
        "Thêm 3 hộp sữa hạnh nhân vào giỏ, chưa đặt hàng.",
        [
            call(a + ".search", query="sữa hạnh nhân"),
            call(a + ".add_to_cart", product_id="fixture-p-1", quantity=3),
        ],
    )
    add(
        a,
        state,
        "Mua 1 hộp yến mạch tím và 2 hộp sữa hạnh nhân rồi đặt giao đến 27 đường Mây Trắng.",
        [
            call(a + ".search", query="yến mạch tím"),
            call(a + ".add_to_cart", product_id="fixture-p-0", quantity=1),
            call(a + ".search", query="sữa hạnh nhân"),
            call(a + ".add_to_cart", product_id="fixture-p-1", quantity=2),
            call(a + ".checkout", address="27 đường Mây Trắng"),
        ],
    )
    add(
        a,
        state,
        "Thêm yến mạch tím vào giỏ; tôi chưa quyết định số hộp, hãy hỏi lại số lượng.",
        [
            call(a + ".search", query="yến mạch tím"),
            ask(a + ".add_to_cart", "quantity"),
        ],
    )

    a = "recipes"
    state = {
        "recipes": [
            {
                "id": f"fixture-r-{i}",
                "name": n,
                "servings": 2,
                "ingredients": [{"name": "đậu xanh", "quantity": 100, "unit": "g"}],
                "steps": ["Rửa sạch nguyên liệu.", "Nấu trong 20 phút."],
            }
            for i, n in enumerate(["cháo đậu xanh", "súp nấm rơm"])
        ],
        "saved": [],
    }
    add(
        a,
        state,
        "Tìm nguyên liệu cháo đậu xanh cho 4 người.",
        [call(a + ".search", query="cháo đậu xanh", servings=4)],
    )
    add(
        a,
        state,
        "Tìm, xem đầy đủ cách làm rồi lưu công thức súp nấm rơm.",
        [
            call(a + ".search", query="súp nấm rơm"),
            call(a + ".get", recipe_id="fixture-r-1"),
            call(a + ".save", recipe_id="fixture-r-1"),
        ],
    )
    add(
        a,
        state,
        "Tìm và lưu cả công thức cháo đậu xanh và súp nấm rơm.",
        [
            call(a + ".search", query="cháo đậu xanh"),
            call(a + ".save", recipe_id="fixture-r-0"),
            call(a + ".search", query="súp nấm rơm"),
            call(a + ".save", recipe_id="fixture-r-1"),
        ],
    )
    add(
        a,
        state,
        "Lưu một công thức giúp tôi, nhưng tôi chưa chọn món nào; hỏi tôi món cần lưu.",
        [ask(a + ".save", "recipe_id")],
    )

    a = "parking"
    state = {
        "lots": [
            {
                "id": "fixture-lot",
                "name": "Bãi Hoa Cau",
                "area": "Hoa Cau",
                "price_per_hour": 12000,
                "available_spots": 8,
            }
        ],
        "sessions": [
            {
                "id": "fixture-session",
                "lot_id": "fixture-lot",
                "status": "reserved",
                "hours": 1,
            }
        ],
    }
    add(
        a,
        state,
        "Đặt chỗ ở bãi Hoa Cau từ 9 giờ sáng ngày 19/8/2026 trong 2 giờ.",
        [
            call(a + ".find", near="Hoa Cau"),
            call(
                a + ".reserve",
                lot_id="fixture-lot",
                from_time="2026-08-19T09:00:00+07:00",
                hours=2,
            ),
        ],
    )
    add(
        a,
        state,
        "Xem các phiên đỗ xe và kết thúc phiên đang hoạt động duy nhất.",
        [
            call(a + ".list_sessions"),
            call(a + ".end_session", session_id="fixture-session"),
        ],
    )
    add(
        a,
        state,
        "Tìm bãi đỗ quanh Hoa Cau, chưa đặt chỗ.",
        [call(a + ".find", near="Hoa Cau")],
    )
    add(
        a,
        state,
        "Đặt bãi Hoa Cau từ 9 giờ sáng 19/8/2026; tôi chưa chọn số giờ, hãy hỏi lại.",
        [call(a + ".find", near="Hoa Cau"), ask(a + ".reserve", "hours")],
    )

    a = "public_transit"
    state = {
        "card_balance": 11000,
        "routes": [
            {
                "id": "fixture-bus",
                "name": "Tuyến Sao Mai",
                "stops": ["Bến Sen", "Cầu Tre", "Vườn Đào"],
                "fare": 8000,
            }
        ],
        "departures": [{"stop": "Bến Sen", "route": "fixture-bus", "time": "08:30"}],
        "topups": [],
    }
    add(
        a,
        state,
        "Tìm tuyến từ Bến Sen đến Vườn Đào, rồi xem các chuyến sắp tới ở Bến Sen.",
        [
            call(a + ".find_routes", origin="Bến Sen", destination="Vườn Đào"),
            call(a + ".next_departures", stop="Bến Sen"),
        ],
    )
    add(
        a,
        state,
        "Nạp 60000 đồng vào thẻ giao thông.",
        [call(a + ".topup_card", amount=60000)],
    )
    add(
        a,
        state,
        "Tìm đường bằng phương tiện công cộng từ Cầu Tre đến Vườn Đào.",
        [call(a + ".find_routes", origin="Cầu Tre", destination="Vườn Đào")],
    )
    add(
        a,
        state,
        "Nạp thẻ giao thông giúp tôi; hỏi lại vì tôi chưa nói số tiền.",
        [ask(a + ".topup_card", "amount")],
    )

    a = "pantry"
    state = {
        "items": [
            {"id": f"fixture-i-{i}", "name": n, "stock": 9, "unit": "gói"}
            for i, n in enumerate(["mì gạo", "đậu đỏ"])
        ]
    }
    add(
        a,
        state,
        "Ghi nhận tôi đã dùng 2 gói mì gạo trong tủ bếp.",
        [
            call(a + ".list_items"),
            call(a + ".consume", item_id="fixture-i-0", quantity=2),
        ],
    )
    add(
        a,
        state,
        "Trừ trong tủ bếp 1 gói mì gạo và 3 gói đậu đỏ vừa dùng.",
        [
            call(a + ".list_items"),
            call(a + ".consume", item_id="fixture-i-0", quantity=1),
            call(a + ".consume", item_id="fixture-i-1", quantity=3),
        ],
    )
    add(
        a,
        state,
        "Xem trong tủ bếp còn những gì, không thay đổi số lượng.",
        [call(a + ".list_items")],
    )
    add(
        a,
        state,
        "Ghi nhận đã dùng mì gạo, nhưng tôi chưa nói bao nhiêu gói; hãy hỏi lại.",
        [call(a + ".list_items"), ask(a + ".consume", "quantity")],
    )

    a = "train_bus_tickets"
    state = {
        "trips": [
            {
                "id": "fixture-trip",
                "type": "bus",
                "operator": "Mây Hồng",
                "origin": "Huế",
                "destination": "Đà Nẵng",
                "date": "2026-08-20",
                "depart": "10:00",
                "arrive": "12:00",
                "price": 95000,
                "seats_left": 12,
            }
        ],
        "bookings": [
            {
                "id": "fixture-booking",
                "trip_id": "fixture-trip",
                "seats": 1,
                "status": "confirmed",
            }
        ],
    }
    search = call(
        a + ".search",
        origin="Huế",
        destination="Đà Nẵng",
        date="2026-08-20",
        type="bus",
    )
    add(
        a,
        state,
        "Đặt 2 chỗ xe khách từ Huế đi Đà Nẵng ngày 20/8/2026 trên chuyến tìm được.",
        [search, call(a + ".book", trip_id="fixture-trip", seats=2)],
    )
    add(
        a,
        state,
        "Xem vé tàu xe của tôi rồi hủy vé đang xác nhận duy nhất.",
        [call(a + ".my_bookings"), call(a + ".cancel", booking_id="fixture-booking")],
    )
    add(a, state, "Tìm xe khách Huế đi Đà Nẵng ngày 20/8/2026, chưa đặt.", [search])
    add(
        a,
        state,
        "Tìm xe khách Huế đi Đà Nẵng; tôi chưa chọn ngày đi, hãy hỏi lại.",
        [ask(a + ".search", "date")],
    )

    a = "ecommerce"
    state = {
        "products": products(["bình giữ nhiệt xanh"]),
        "cart": [],
        "orders": [
            {
                "id": "fixture-order-0",
                "status": "shipping",
                "items": [{"name": "đèn bàn bạc"}],
            },
            {
                "id": "fixture-order-1",
                "status": "delivered",
                "items": [{"name": "cốc gốm vàng"}],
            },
        ],
        "returns": [],
    }
    add(
        a,
        state,
        "Mua 2 bình giữ nhiệt xanh, giao đến 36 đường Sương Mai, trả tiền khi nhận hàng.",
        [
            call(a + ".search", query="bình giữ nhiệt xanh"),
            call(a + ".add_to_cart", product_id="fixture-p-0", quantity=2),
            call(a + ".checkout", address="36 đường Sương Mai", payment="cod"),
        ],
    )
    add(
        a,
        state,
        "Xem các đơn mua sắm và hủy đơn đèn bàn bạc đang vận chuyển.",
        [
            call(a + ".order_status"),
            call(a + ".cancel_order", order_id="fixture-order-0"),
        ],
    )
    add(
        a,
        state,
        "Xem các đơn mua sắm rồi yêu cầu trả đơn cốc gốm vàng đã giao vì hàng bị vỡ.",
        [
            call(a + ".order_status"),
            call(a + ".request_return", order_id="fixture-order-1", reason="damaged"),
        ],
    )
    add(
        a,
        state,
        "Thêm bình giữ nhiệt xanh vào giỏ; chưa biết mua mấy cái nên hãy hỏi số lượng.",
        [
            call(a + ".search", query="bình giữ nhiệt xanh"),
            ask(a + ".add_to_cart", "quantity"),
        ],
    )

    a = "event_tickets"
    state = {
        "events": [
            {"id": f"fixture-event-{i}", "name": n, "price": 180000, "available": 20}
            for i, n in enumerate(["Đêm Sáo Trúc", "Kịch Mùa Hạ"])
        ],
        "bookings": [],
    }
    for i, name in enumerate(["Đêm Sáo Trúc", "Kịch Mùa Hạ"]):
        add(
            a,
            state,
            f"Đặt {i + 2} vé sự kiện {name}.",
            [
                call(a + ".search", query=name),
                call(a + ".book", event_id=f"fixture-event-{i}", quantity=i + 2),
            ],
        )
    add(
        a,
        state,
        "Tìm sự kiện Đêm Sáo Trúc, chưa mua vé.",
        [call(a + ".search", query="Đêm Sáo Trúc")],
    )
    add(
        a,
        state,
        "Mua vé Đêm Sáo Trúc; chưa nói số vé nên hãy hỏi lại.",
        [call(a + ".search", query="Đêm Sáo Trúc"), ask(a + ".book", "quantity")],
    )

    a = "stocks"
    state = {
        "quotes": [
            {"symbol": "SYN", "name": "Công ty giả lập Sao Yên", "price": 42000}
        ],
        "holdings": [{"symbol": "SYN", "quantity": 300, "price": 42000}],
        "orders": [],
        "alerts": [],
    }
    add(
        a,
        state,
        "Xem giá SYN rồi đặt mua 20 cổ phiếu SYN giá giới hạn 41000 đồng.",
        [
            call(a + ".get_quote", symbol="SYN"),
            call(
                a + ".place_order", symbol="SYN", side="buy", quantity=20, price=41000
            ),
        ],
    )
    add(
        a,
        state,
        "Xem danh mục rồi bán 30 cổ phiếu SYN theo giá thị trường.",
        [
            call(a + ".get_portfolio"),
            call(a + ".place_order", symbol="SYN", side="sell", quantity=30),
        ],
    )
    add(
        a,
        state,
        "Đặt cảnh báo khi SYN vượt 45000 đồng.",
        [call(a + ".set_price_alert", symbol="SYN", price=45000, direction="above")],
    )
    add(
        a,
        state,
        "Mua cổ phiếu SYN giá thị trường; tôi chưa nói số lượng, hãy hỏi lại.",
        [ask(a + ".place_order", "quantity")],
    )

    a = "translator"
    phrases = [
        ("Chúc một ngày an lành", "en", "Have a peaceful day"),
        ("Hẹn gặp bên hồ", "fr", "Rendez-vous au lac"),
        ("Tôi thích mưa mùa hè", "ja", "夏の雨が好きです"),
    ]
    state = {
        "dictionary": [
            {"text": text, "to_lang": lang, "translation": translated}
            for text, lang, translated in phrases
        ]
    }
    for (text, lang, _), language in zip(phrases, ["Anh", "Pháp", "Nhật"]):
        add(
            a,
            state,
            f'Dịch nguyên câu "{text}" sang tiếng {language}.',
            [call(a + ".translate", text=text, to_lang=lang)],
        )
    add(
        a,
        state,
        'Dịch "Gió ngoài hiên"; tôi chưa chọn ngôn ngữ đích, hãy hỏi lại.',
        [ask(a + ".translate", "to_lang")],
    )

    a = "habit_tracker"
    state = {
        "habits": [
            {
                "id": f"fixture-h-{i}",
                "name": n,
                "streak": 2,
                "last_logged": "2026-08-17",
            }
            for i, n in enumerate(["tập sáo", "đọc thơ"])
        ],
        "logs": [],
    }
    add(
        a,
        state,
        "Ghi nhận hôm nay tôi đã tập sáo.",
        [
            call(a + ".list_habits"),
            call(a + ".log", habit_id="fixture-h-0", date="2026-08-18"),
        ],
    )
    add(
        a,
        state,
        "Ghi nhận cả tập sáo và đọc thơ đã hoàn thành hôm nay.",
        [
            call(a + ".list_habits"),
            call(a + ".log", habit_id="fixture-h-0", date="2026-08-18"),
            call(a + ".log", habit_id="fixture-h-1", date="2026-08-18"),
        ],
    )
    add(a, state, "Liệt kê các thói quen đang theo dõi.", [call(a + ".list_habits")])
    add(
        a,
        state,
        "Ghi bù việc đọc thơ vào một ngày trước đây; tôi chưa nhớ ngày, hãy hỏi lại.",
        [call(a + ".list_habits"), ask(a + ".log", "date")],
    )
    if len(tasks) != 44 or any(sum(t["app"] == a for t in tasks) != 4 for a in APPS):
        raise ValueError("Fixed authorized denominator changed")
    return tasks


def visible_messages(task, policy="original"):
    if policy not in POLICIES:
        raise ValueError("Unknown teacher policy")
    item = task["visible_input"]
    if set(item) != {"context", "history", "request"}:
        raise ValueError("Unexpected teacher input fields")
    context = item["context"]
    if set(context) - {"current_time", "timezone", "user_profile", "installed_apps"}:
        raise ValueError("Unexpected context fields")
    if any(set(a) != {"tools"} for a in context["installed_apps"].values()):
        raise ValueError("State must not reach teacher")
    return [
        {
            "role": "system",
            "content": SYSTEM + (GROUNDING_POLICY if policy == "grounded" else ""),
        },
        {"role": "user", "content": canonical(item)},
    ]


def load_runtime(package):
    package = Path(package).resolve()
    old = sys.modules.get("zaic_tools")
    if old and Path(old.__file__).resolve().parent != package:
        raise ValueError("Runtime already imported from another path")
    sys.path.insert(0, str(package.parent))
    sys.dont_write_bytecode = True
    return importlib.import_module("zaic_tools")


def prepare(catalog_path, runtime_path, output):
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
    save(output / "catalog.json", catalog)
    # Copy code only. No recursive copy of the public split or state directories.
    manifest = {}
    for path in sorted(Path(runtime_path).rglob("*.py")):
        rel = path.relative_to(runtime_path)
        if path.is_symlink() or not (len(rel.parts) == 1 or rel.parts[0] == "apps"):
            raise ValueError("Unexpected runtime source layout")
        dest = output / "zaic_tools" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
        manifest["zaic_tools/" + rel.as_posix()] = digest(dest)
    runtime = load_runtime(output / "zaic_tools")
    tasks = invented_tasks(catalog)
    for task in tasks:
        visible_messages(task)
        oracle = runtime.Session(task["id"], task["initial_state"], catalog)
        results = [
            oracle.call(c["name"], c["arguments"]) for c in task["reference_calls"]
        ]
        if any(not r.get("ok") or r.get("done") is False for r in results):
            raise ValueError("Invalid invented task: " + task["id"])
        task["reference_hash"] = oracle.get_state_hash()
        task["reference_results"] = results
    save(output / "tasks.json", tasks)
    manifest.update({p: digest(output / p) for p in ("catalog.json", "tasks.json")})
    save(
        output / "manifest.json",
        {
            "version": 1,
            "slots": 44,
            "apps": list(APPS),
            "input_policy": "catalog/code plus invented fixtures only",
            "teacher": TEACHER,
            "revision": REVISION,
            "files_sha256": manifest,
        },
    )
    return {
        "slots": 44,
        "apps": len(APPS),
        "oracle_execution_pass": 44,
        "source_files": len(manifest),
        "teacher_run": False,
    }


def parse_reply(text):
    matches = re.findall(r"<tool_call>\s*(.*?)\s*</tool_call>", text, re.DOTALL)
    if not matches:
        if (
            not text.strip()
            or any(t in text for t in ("<tool", "</tool", "<function", "<think"))
            or text.lstrip().startswith(("{", "[", "```"))
        ):
            raise ValueError("Malformed completion")
        return None
    if (
        len(matches) != 1
        or re.sub(r"<tool_call>.*?</tool_call>", "", text, flags=re.DOTALL).strip()
    ):
        raise ValueError("Expected exactly one call without prose")
    action = json.loads(matches[0])
    if (
        not isinstance(action, dict)
        or set(action) != {"name", "arguments"}
        or not isinstance(action["name"], str)
        or not isinstance(action["arguments"], dict)
    ):
        raise ValueError("Malformed call")
    canonical(action)
    return action


def verify(task, outcome, catalog):
    """Independent contract: exact writes/effect plus required read evidence."""
    reasons = []
    observations = outcome["observations"]
    calls = outcome["actual_calls"]
    if [s["action"] for s in observations] != calls:
        reasons.append("observation_call_mismatch")
    if any(c["name"] == "sys.ask_missing_info" for c in calls[:-1]):
        reasons.append("action_after_terminal_ask")
    if not outcome["completed"]:
        reasons.append("incomplete")
    if any(
        not s["result"].get("ok") or s["result"].get("done") is False
        for s in observations
    ):
        reasons.append("rejected_or_no_effect_call")
    reads = {
        t["name"]
        for a in catalog["apps"]
        for t in a["tools"]
        if t.get("kind") == "read"
    }
    writes = lambda calls: [c for c in calls if c["name"] not in reads]
    if writes(outcome["actual_calls"]) != writes(task["reference_calls"]):
        reasons.append("intent_write_mismatch")
    if outcome["state_hash"] != task["reference_hash"]:
        reasons.append("effect_mismatch")

    # Read query paraphrases may pass only when the returned data is identical.
    # Explicit source language is optional and does not change translation intent.
    def read_result(name, value):
        value = copy.deepcopy(value)
        if name == "translator.translate":
            value.pop("from_lang", None)
        return value

    optional_reads = optional_clarification_reads(task, reads)
    for index, (action, result) in enumerate(
        zip(task["reference_calls"], task["reference_results"], strict=True)
    ):
        if index in optional_reads:
            continue
        if action["name"] in reads and not any(
            s["action"]["name"] == action["name"]
            and read_result(action["name"], s["result"])
            == read_result(action["name"], result)
            for s in observations
        ):
            reasons.append("missing_required_read")
    # IDs referenced by a write must be grounded in an earlier real result.
    specs = {t["name"]: t for a in catalog["apps"] for t in a["tools"]}

    def strings(value):
        if isinstance(value, str):
            return {value}
        if isinstance(value, dict):
            return set().union(*(strings(v) for v in value.values()))
        if isinstance(value, list):
            return set().union(*(strings(v) for v in value))
        return set()

    observed_values = strings(task["visible_input"].get("history", []))
    for step in observations:
        action = step["action"]
        for key, prop in (
            specs.get(action["name"], {})
            .get("parameters", {})
            .get("properties", {})
            .items()
        ):
            if (
                prop.get("x-ref")
                and key in action["arguments"]
                and action["arguments"][key] not in observed_values
            ):
                reasons.append("ungrounded_id")
        observed_values |= strings(step["result"])
    return {"accepted": not reasons, "reasons": sorted(set(reasons))}


def optional_clarification_reads(task, reads):
    """Apply a trusted task contract, never a policy inferred from predictions.

    Train gold contains both immediate asks and asks after lookup. A lookup is
    optional only when the contract establishes missing information from visible
    input already, and the entire trajectory ends in an ask without any write.
    Ambiguous retrieved records and explicit user-requested reads remain required.
    Legacy tasks without this reviewed annotation keep the original strict rule.
    """
    contract = task.get("clarification_contract")
    if contract is None:
        return set()
    calls = task["reference_calls"]
    if (
        not calls
        or calls[-1]["name"] != "sys.ask_missing_info"
        or contract.get("ask") != calls[-1]["arguments"]
        or contract.get("basis") not in {"visible_missing", "retrieved_ambiguity"}
    ):
        raise ValueError("Invalid clarification contract")
    optional = contract.get("optional_read_indices", [])
    if (
        not isinstance(optional, list)
        or any(type(i) is not int or i < 0 or i >= len(calls) - 1 for i in optional)
        or len(set(optional)) != len(optional)
        or any(calls[i]["name"] not in reads for i in optional)
        or (optional and contract["basis"] != "visible_missing")
        or (optional and any(c["name"] not in reads for c in calls[:-1]))
    ):
        raise ValueError("Cannot waive required reads or writes")
    return set(optional)


def solve(task, catalog, env, backend, policy="original"):
    messages = visible_messages(task, policy)
    names = {
        name
        for app in task["visible_input"]["context"]["installed_apps"].values()
        for name in app["tools"]
    } | {"sys.ask_missing_info"}
    schemas = [
        {"type": "function", "function": t}
        for a in catalog["apps"]
        for t in a["tools"]
        if t["name"] in names
    ]
    specs = {s["function"]["name"]: s["function"] for s in schemas}
    observations, generations = [], []
    completed, failure = False, None
    started = time.monotonic()
    try:
        for turn in range(12):
            reply = backend.complete(messages, schemas)
            generations.append(reply)
            action = parse_reply(reply)
            if action is None:
                completed = True
                break
            if action["name"] not in names:
                raise ValueError("Tool not installed")
            if (
                set(action["arguments"])
                - specs[action["name"]]["parameters"].get("properties", {}).keys()
            ):
                raise ValueError("Unknown schema argument")
            result = env.call(action["name"], action["arguments"])
            observations.append({"action": action, "result": result})
            if not result.get("ok") or result.get("done") is False:
                raise ValueError("Rejected or ineffective call")
            messages += [
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {"type": "function", "id": f"c{turn}", "function": action}
                    ],
                },
                {
                    "role": "tool",
                    "name": action["name"],
                    "tool_call_id": f"c{turn}",
                    "content": canonical(result),
                },
            ]
        else:
            raise ValueError("Turn limit")
    except (ValueError, RuntimeError, TypeError, KeyError) as error:
        failure = type(error).__name__ + ": " + str(error)[:250]
    return {
        "id": task["id"],
        "app": task["app"],
        "completed": completed,
        "failure": failure,
        "actual_calls": env.get_tool_calls(),
        "state_hash": env.get_state_hash(),
        "observations": observations,
        "generations": generations,
        "elapsed_seconds": time.monotonic() - started,
    }


def decode_teacher_completion(tokens, tokenizer, *, stop_at_call=False):
    """Accept EOS or the explicit call boundary, never a token-budget fragment."""
    if not tokens:
        raise ValueError("Empty teacher completion")
    ended = tokens[-1] == tokenizer.eos_token_id
    text = tokenizer.decode(tokens[:-1] if ended else tokens, skip_special_tokens=False)
    if ended:
        return text
    # The decoder must stop on the first complete protocol record, without prose,
    # another call, duplicate JSON wrapper or an incomplete call.
    if (
        stop_at_call
        and text.rstrip().endswith("</tool_call>")
        and parse_reply(text) is not None
    ):
        return text
    raise ValueError("Truncated teacher completion")


class CudaTeacher:
    def __init__(self, model_path, policy="original"):
        if policy not in POLICIES:
            raise ValueError("Unknown teacher policy")
        self.policy = policy
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(
            model_path, local_files_only=True
        )
        self.model = AutoModelForCausalLM.from_pretrained(
            model_path,
            local_files_only=True,
            torch_dtype=torch.float16,
            device_map={"": 0},
            attn_implementation="sdpa",
            quantization_config=BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=torch.float16,
            ),
        ).eval()
        torch.manual_seed(1944)

    def complete(self, messages, tools):
        prompt = self.tokenizer.apply_chat_template(
            messages,
            tools=tools,
            tokenize=False,
            enable_thinking=False,
            add_generation_prompt=True,
        )
        inputs = self.tokenizer(
            prompt, return_tensors="pt", add_special_tokens=False
        ).to("cuda:0")
        size = inputs.input_ids.shape[1]
        if size + 512 > 16384:
            raise ValueError("Context budget; no truncation")
        with self.torch.inference_mode():
            stopping = (
                {"stop_strings": ["</tool_call>"], "tokenizer": self.tokenizer}
                if self.policy == "grounded"
                else {}
            )
            output = self.model.generate(
                **inputs,
                max_new_tokens=512,
                do_sample=False,
                pad_token_id=self.tokenizer.eos_token_id,
                **stopping,
            )
        tokens = output[0, size:].tolist()
        return decode_teacher_completion(
            tokens, self.tokenizer, stop_at_call=self.policy == "grounded"
        )


def run(bundle, model, output, policy="original"):
    bundle, output = Path(bundle), Path(output)
    manifest = json.loads((bundle / "manifest.json").read_text())
    for rel, sha in manifest["files_sha256"].items():
        if digest(bundle / rel) != sha:
            raise ValueError("Bundle hash mismatch")
    tasks = json.loads((bundle / "tasks.json").read_text())
    catalog = json.loads((bundle / "catalog.json").read_text())
    if (
        manifest["slots"] != 44
        or len(tasks) != 44
        or len({t["id"] for t in tasks}) != 44
    ):
        raise ValueError("Fixed slots changed")
    output.mkdir(parents=True, exist_ok=False)
    runtime = load_runtime(bundle / "zaic_tools")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    teacher = CudaTeacher(model, policy)
    generated = output / "generated"
    (generated / "synthetic").mkdir(parents=True)
    save(generated / "synthetic/synthetic_tools_catalog.json", catalog)
    started, outcomes = time.monotonic(), []
    for task in tasks:
        if time.monotonic() - started > 3.5 * 3600:
            break
        directory = generated / "synthetic/synthetic_environment" / task["id"]
        directory.mkdir(parents=True)
        save(directory / "state.json", task["initial_state"])
        env = runtime.ToolEnv("synthetic", task["id"], root=generated)
        outcome = solve(task, catalog, env, teacher, policy)
        outcome["verification"] = verify(task, outcome, catalog)
        outcomes.append(outcome)
        with (output / "attempts.jsonl").open("a") as handle:
            handle.write(canonical(outcome) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        print(
            canonical(
                {
                    "completed_slots": len(outcomes),
                    "accepted": sum(o["verification"]["accepted"] for o in outcomes),
                }
            ),
            flush=True,
        )
    accepted = [o for o in outcomes if o["verification"]["accepted"]]
    report = {
        "attempted": len(outcomes),
        "fixed_denominator": 44,
        "accepted": len(accepted),
        "accepted_apps": sorted({o["app"] for o in accepted}),
        "teacher": TEACHER,
        "revision": REVISION,
        "teacher_policy": policy,
        "elapsed_seconds": time.monotonic() - started,
        "development_gate": len(outcomes) == 44
        and len(accepted) >= 40
        and {o["app"] for o in accepted} == set(APPS),
        "training_authorized": False,
        "scale_up_authorized": False,
        "manifest_sha256": digest(bundle / "manifest.json"),
    }
    save(output / "report.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("--catalog", type=Path, required=True)
    prep.add_argument("--runtime", type=Path, required=True)
    prep.add_argument("--output", type=Path, required=True)
    runner = sub.add_parser("run")
    runner.add_argument("--bundle", type=Path, required=True)
    runner.add_argument("--model", type=Path, required=True)
    runner.add_argument("--output", type=Path, required=True)
    runner.add_argument("--policy", choices=POLICIES, default="original")
    args = parser.parse_args()
    result = (
        prepare(args.catalog, args.runtime, args.output)
        if args.mode == "prepare"
        else run(args.bundle, args.model, args.output, args.policy)
    )
    print(canonical(result))
