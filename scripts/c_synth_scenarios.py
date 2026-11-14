"""Spoken C13 extension of U2's invented fixtures, with independent typed goals.

Only catalog/runtime and C-authored banks are inputs. Wording never determines
calls. All IDs are resolved by the solver from state or an actual historical read.
"""

from __future__ import annotations

import copy
import json
import random
import re
import string
from datetime import date, timedelta
from pathlib import Path

from v19_program_tasks import blueprints
from v19_synthetic import call

FAMILIES = {
    "single": 20,
    "lookup_act": 20,
    "conditions": 15,
    "multi_item": 8,
    "date_time": 8,
    "history_correction": 12,
    "mixed": 7,
    "ask": 6,
    "empty": 4,
}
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
DATE_APPS = ("grocery", "parking", "train_bus_tickets", "habit_tracker")
PRICE_PATHS = {
    "grocery": ["products", 0, "price"],
    "ecommerce": ["products", 0, "price"],
    "parking": ["lots", 0, "price_per_hour"],
    "train_bus_tickets": ["trips", 0, "price"],
    "event_tickets": ["events", 0, "price"],
    "stocks": ["quote", "price"],
    "public_transit": ["routes", 0, "fare"],
}
WORDS = ("không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín", "mười")
TOPICS = dict(
    zip(
        APPS,
        (
            "đi chợ",
            "công thức nấu ăn",
            "gửi xe",
            "xe buýt",
            "tủ bếp",
            "vé tàu xe",
            "mua sắm",
            "vé sự kiện",
            "cổ phiếu",
            "dịch thuật",
            "thói quen",
        ),
    )
)
FOODS = (
    "bột gạo",
    "bột ngô",
    "bột đậu",
    "hạt mè",
    "hạt điều",
    "hạt kê",
    "hạt sen",
    "hạt dẻ",
    "hạt hướng dương",
    "ngũ cốc",
    "đậu lăng",
    "đậu hà lan",
    "hạt bí",
    "gạo nếp",
    "gạo tẻ",
)
QUALITIES = (
    "rang nhạt",
    "nguyên hạt",
    "hữu cơ",
    "loại mịn",
    "sấy khô",
    "loại nhỏ",
    "thơm nhẹ",
    "loại đặc biệt",
)
PLACES = (
    "An Bình",
    "Trúc Xanh",
    "Lá Đỏ",
    "Hoa Nắng",
    "Vườn Mơ",
    "Bến Gió",
    "Đồi Cỏ",
    "Ngọc Bích",
    "Hương Lúa",
    "Mây Ngàn",
    "Sông Nhỏ",
    "Cánh Diều",
    "Vạt Nắng",
    "Suối Trong",
    "Hồ Xanh",
    "Bờ Cát",
)
CITIES = (
    "Huế",
    "Đà Nẵng",
    "Hà Nội",
    "Hải Phòng",
    "Vinh",
    "Nha Trang",
    "Đà Lạt",
    "Cần Thơ",
    "Quy Nhơn",
    "Đồng Hới",
)
HABITS = (
    "đọc sách",
    "tập đàn",
    "đi bộ",
    "tập thở",
    "tưới cây",
    "vẽ ký họa",
    "viết nhật ký",
    "học từ mới",
    "tập giãn cơ",
    "dọn bàn",
    "đọc truyện",
    "luyện chữ",
    "nghe nhạc",
    "tập hát",
)
TRANSLATIONS = [
    ("Chiếc cốc màu xanh", "The cup is blue"),
    ("Tôi mang theo một quyển sách", "I brought a book"),
    ("Cửa sổ đang mở", "The window is open"),
    ("Xin cho tôi một chiếc thìa", "Please give me a spoon"),
    ("Chiếc ghế ở bên cửa", "The chair is by the door"),
    ("Tôi thích đi bộ buổi sáng", "I like morning walks"),
    ("Tôi cần một chiếc khăn", "I need a towel"),
    ("Chiếc túi nằm trên bàn", "The bag is on the table"),
]


def num(n, rng):
    return WORDS[n] if n < len(WORDS) and rng.random() < 0.5 else str(n)


def banks_at(path):
    banks = {
        app: json.loads((Path(path) / (app + ".yaml")).read_text()) for app in APPS
    }
    for bank in banks.values():
        reserve = bank.get("portfolio_reserve")
        if reserve and (
            any(len(set(reserve.get(mode, []))) < 20 for mode in
                ("conditional_known", "conditional_unknown", "history"))
            or not reserve.get("logic_words")
        ):
            raise ValueError("Retained quantities require twenty authored forms per mode")
        portfolio = bank.get("portfolio_quantity")
        if portfolio and (
            any(len(set(portfolio.get(mode, []))) < 20 for mode in
                ("known", "unknown", "conditional_known", "conditional_unknown", "history"))
            or not portfolio.get("logic_words")
        ):
            raise ValueError("Portfolio quantities require twenty authored forms per mode")
        closure = bank.get("session_closure")
        if closure and (
            any(len(set(closure.get(mode, []))) < 20
                for mode in ("lookup", "known", "completed", "history_lookup"))
            or not closure.get("logic_words")
        ):
            raise ValueError("Session closure requires twenty authored forms per mode")
        exclusions = bank.get("language_exclusions")
        if exclusions and len(set(exclusions)) < 20:
            raise ValueError("Language exclusions require twenty authored forms")
        servings = bank.get("recipe_servings")
        if servings and (
            any(len(set(servings.get(mode, []))) < 20 for mode in ("original", "scaled"))
            or not servings.get("logic_words")
        ):
            raise ValueError("Recipe servings require twenty authored forms per mode")
        scope = bank.get("order_status_scope")
        if scope and (
            any(len(set(scope.get(mode, []))) < 20 for mode in ("all", "selected"))
            or not scope.get("logic_words")
        ):
            raise ValueError("Order-status scope requires twenty authored forms per mode")
        prices = bank.get("product_price_filters")
        if prices:
            from c_synth_product_price_filters import CAPS

            if (
                any(len(set(prices.get(mode, []))) < 20 for mode in ("all", "capped"))
                or set(prices.get("spoken_amounts", {})) != {str(v) for v in CAPS}
                or not all(prices["spoken_amounts"].values())
                or not prices.get("logic_words")
            ):
                raise ValueError("Product price filters require twenty forms and authored money words")
        departures = bank.get("departure_routes")
        if departures and (
            any(len(set(departures.get(mode, []))) < 20 for mode in ("all", "filtered"))
            or not departures.get("logic_words")
        ):
            raise ValueError("Departure filters require twenty authored forms per mode")
        languages = bank.get("translation_languages")
        if languages:
            codes = {"vi", "en", "ja", "ko", "zh", "fr"}
            if (
                any(len(set(languages.get(mode, []))) < 20 for mode in ("auto", "explicit"))
                or not languages.get("logic_words")
                or set(languages.get("names", {})) != codes
                or not languages.get("examples")
                or any(set(e) != codes or not all(e.values()) for e in languages["examples"])
            ):
                raise ValueError("Translation languages require authored forms and complete literal fixtures")
        prices = bank.get("stock_order_prices")
        if prices and (
            any(len(set(prices.get(mode, []))) < 20 for mode in ("market", "limit"))
            or not prices.get("logic_words")
        ):
            raise ValueError("Stock prices need twenty forms per order mode")
        checkout = bank.get("optional_checkout")
        if checkout and (
            any(len(set(checkout.get(mode, []))) < 20
                for mode in ("defaults", "explicit"))
            or not checkout.get("logic_words")
        ):
            raise ValueError("Optional checkout needs twenty forms per presence mode")
        ranked = bank.get("tied_choice")
        if ranked and (
            any(len(set(ranked.get(view, []))) < 20 for view in ("known", "unknown"))
            or not ranked.get("history_request")
            or not ranked.get("logic_words")
        ):
            raise ValueError("Secondary ranking requires twenty forms per history view")
        joined = bank.get("joined_booking")
        if joined and (
            any(len(set(joined.get(view, []))) < 20 for view in ("known", "unknown"))
            or not joined.get("history_request")
            or not joined.get("logic_words")
        ):
            raise ValueError("Booking joins require twenty forms per history view")
        for status in bank.get("status_guard", {}).values():
            if (
                any(
                    len(set(status.get(view, []))) < 20 for view in ("known", "unknown")
                )
                or not status.get("history_request")
                or not status.get("logic_words")
            ):
                raise ValueError(
                    "Status conditions require twenty forms per history view"
                )
        joint = bank.get("budget_availability")
        if joint and (
            len(set(joint.get("phrases", []))) < 20
            or not joint.get("availability")
            or not joint.get("unit")
            or not joint.get("logic_words")
        ):
            raise ValueError(
                "Joint conditions require twenty forms and protected logic"
            )
        combined = bank.get("combined_budget")
        if combined and (
            len(set(combined.get("phrases", []))) < 20
            or not combined.get("logic_words")
        ):
            raise ValueError(
                "Combined budgets require twenty forms and protected logic"
            )
        budget = bank.get("total_budget")
        if budget and (
            len(set(budget.get("phrases", []))) < 20
            or not budget.get("unit")
            or not budget.get("logic_words")
        ):
            raise ValueError("Total-budget conditions require twenty forms and a unit")
        progressive = bank.get("progressive_clarification")
        if progressive and (
            progressive.get("tool") not in bank["tools"]
            or not progressive.get("supplied_slot")
            or not progressive.get("remaining_slot")
            or progressive["supplied_slot"] == progressive["remaining_slot"]
            or not progressive.get("question_both")
            or not progressive.get("question_remaining")
            or not progressive.get("logic_words")
            or any(
                len(set(progressive.get(key, []))) < 20
                for key in ("requests", "partial", "answers")
            )
        ):
            raise ValueError(
                "Progressive clarification requires two slots and twenty forms"
            )
        resolved = bank.get("resolved_choice")
        if resolved and (
            any(
                len(set(resolved.get(k, []))) < 20
                for k in ("answers", "pending", "corrections")
            )
            or not resolved.get("question")
            or not resolved.get("waiting_reply")
            or not resolved.get("logic_words")
        ):
            raise ValueError(
                "Resolved choices require twenty forms and protected logic"
            )
        choice = bank.get("candidate_choice")
        if choice and (
            len(set(choice.get("phrases", []))) < 20 or not choice.get("logic_words")
        ):
            raise ValueError(
                "Candidate choices require twenty phrases and protected logic"
            )
        executed = bank.get("executed_history")
        if executed and (
            len(set(executed.get("answers", []))) < 20
            or not executed.get("completed_reply")
            or not executed.get("logic_words")
        ):
            raise ValueError(
                "Executed history requires twenty answers and protected logic"
            )
        exclusions = bank.get("list_exclusions")
        if exclusions and (
            len(set(exclusions.get("phrases", []))) < 20
            or not exclusions.get("logic_words")
        ):
            raise ValueError(
                "List exclusions require twenty phrases and protected logic"
            )
        date_corrections = bank.get("date_corrections")
        if date_corrections and any(
            len(set(date_corrections[key])) < 20 for key in ("pending", "answers")
        ):
            raise ValueError("Date corrections require twenty pending and answer forms")
        temporal = bank.get("spoken_time")
        if temporal and (
            set(temporal["clock"]) != {"exact", "half", "quarter_to"}
            or sum(len(set(v)) for v in temporal["clock"].values()) < 20
            or len(temporal["weekdays"]) != 7
        ):
            raise ValueError(
                "Spoken time requires twenty clock forms and seven weekdays"
            )
        clarification = bank.get("clarification")
        if clarification and (
            clarification.get("tool") not in bank["tools"]
            or not clarification.get("slot")
            or not clarification.get("question")
            or any(
                len(set(clarification.get(key, []))) < 20
                for key in ("requests", "answers")
            )
        ):
            raise ValueError(
                "Clarifications need a tool, slot and 20 request/answer forms"
            )
        for group in (bank["tools"], bank["families"], bank.get("missing_slots", {})):
            if any(len(set(v)) < 20 for v in group.values()):
                raise ValueError("Every tool/family needs 20 distinct phrasings")
        if bank.get("price_conditions") and len(set(bank["price_conditions"])) < 20:
            raise ValueError("Every price-condition bank needs 20 phrasings")
        if bank.get("history_references") and len(set(bank["history_references"])) < 20:
            raise ValueError("Every history-reference bank needs 20 phrasings")
        if bank.get("selection_phrases") and len(set(bank["selection_phrases"])) < 20:
            raise ValueError("Every selection bank needs 20 phrasings")
        if any(len(set(v)) < 20 for v in bank.get("mixed_actions", {}).values()):
            raise ValueError("Every mixed follow-up needs 20 phrasings")
        if bank.get("quantity_corrections") and (
            len(set(bank["quantity_corrections"])) < 20 or not bank.get("quantity_unit")
        ):
            raise ValueError("Quantity corrections need 20 phrasings and a unit")
        for variant in bank.get("ask_variants", []):
            if (
                variant["tool"] not in bank["tools"]
                or not variant["slot"]
                or len(set(variant["phrases"])) < 20
            ):
                raise ValueError(
                    "Every missing-slot variant needs a tool, slot and 20 phrasings"
                )
    return banks


def enrich_context(row, catalog, banks, seed):
    """Add catalog distractors and deferred history without exposing hidden slots."""
    from synthlib import make_env

    rng = random.Random(seed ^ 0xC08)
    available = {a["id"]: a for a in catalog["apps"] if a["id"] != "sys"}
    installed = row["context"]["installed_apps"]
    required = set(installed)
    target_count = min(len(available), rng.randint(8, 14))
    extras = rng.sample(sorted(set(available) - required), target_count - len(required))
    order = list(installed) + extras
    rng.shuffle(order)
    row["context"]["installed_apps"] = {
        app: installed.get(app)
        or {"tools": [t["name"] for t in available[app]["tools"]]}
        for app in order
    }
    row["environment"]["_meta"]["tools"] = [
        name
        for entry in row["context"]["installed_apps"].values()
        for name in entry["tools"]
    ]
    row["meta"]["context_variant"] = "catalog_distractors_v1"
    if not row["history"] and rng.random() < 0.25:
        app = row["meta"]["app"]
        choices = banks[app]["deferred_history"]
        if len(choices) < 20:
            raise ValueError("Deferred history requires 20 authored alternatives")
        # No entity, date, quantity, or ID is supplied here: an unknown ID remains
        # unknown, and a missing required argument remains genuinely missing.
        for pair in rng.sample(choices, rng.choice((1, 2))):
            row["history"].extend(
                [
                    {
                        "role": "user",
                        "audio_text": pair["user"].format(topic=TOPICS[app]),
                    },
                    {"role": "assistant", "text": pair["assistant"]},
                ]
            )
        row["meta"]["history_variant"] = "deferred_no_slots_v1"
    # Availability metadata participates in the official state hash. Preserve
    # all requested calls and their results while recomputing only that hash.
    env = make_env(row)
    for turn in row["history"]:
        for action in turn.get("tool_calls", []):
            env.call(action["name"], copy.deepcopy(action["arguments"]))
    results = [
        env.call(action["name"], copy.deepcopy(action["arguments"]))
        for action in row["label"]["tool_calls"]
    ]
    if results != row["label"]["tool_results"]:
        raise ValueError("Context enrichment changed solver results")
    row["state_hash_final"] = env.get_state_hash()
    return row


def fixture(templates, app, sid, rng):
    """Extend, do not replace, U2 fixtures; vary meaningful values as well as IDs."""
    template = next(t for t in templates if t["app"] == app)
    state = copy.deepcopy(template["initial_state"])
    context = copy.deepcopy(template["visible_input"]["context"])
    today = date(2026, 1, 3) + timedelta(days=rng.randrange(280))
    current = today.isoformat() + "T08:00:00+07:00"
    state["_meta"]["current_time"] = context["current_time"] = current
    f = state[app]
    idmap = {}

    def rename(v):
        if isinstance(v, str) and v.startswith("fixture-"):
            return idmap.setdefault(v, sid + "-" + v)
        if isinstance(v, list):
            return [rename(x) for x in v]
        if isinstance(v, dict):
            return {k: rename(x) for k, x in v.items()}
        return v

    state = rename(state)
    f = state[app]
    item = lambda: rng.choice(FOODS) + " " + rng.choice(QUALITIES)
    place = rng.choice(PLACES)
    origin, destination = rng.sample(CITIES, 2)
    values = {
        "q": rng.randint(1, 6),
        "amount": rng.randrange(20, 180) * 1000,
        "address": f"{rng.randint(2, 390)} đường {rng.choice(PLACES)}",
        "place": place,
        "origin": origin,
        "destination": destination,
        "day": today + timedelta(days=rng.randint(1, 7)),
        "today": today,
        "hour": rng.randint(9, 19),
        "price": rng.randrange(20, 90) * 1000,
        "symbol": "Z" + "".join(rng.choices(string.ascii_uppercase, k=3)),
        "side": rng.choice(("buy", "sell")),
        "direction": rng.choice(("above", "below")),
        "payment": rng.choice(("cod", "ewallet", "bank")),
        "reason": rng.choice(("damaged", "wrong_item", "changed_mind", "other")),
    }
    if app in ("grocery", "ecommerce"):
        names = (
            [item(), item()]
            if app == "grocery"
            else [
                rng.choice(
                    (
                        "bình nước",
                        "hộp bút",
                        "túi vải",
                        "đèn đọc sách",
                        "bút máy",
                        "sổ tay",
                    )
                )
                + " "
                + rng.choice(
                    (
                        "xanh ngọc",
                        "đỏ nâu",
                        "vàng nhạt",
                        "tím than",
                        "xám bạc",
                        "nâu đất",
                    )
                )
                for _ in range(2)
            ]
        )
        while names[1] == names[0]:
            names[1] = item() if app == "grocery" else names[1] + " loại lớn"
        original = f["products"][0]
        f["products"] = [
            dict(
                copy.deepcopy(original),
                id=sid + f"-product-{i}",
                name=n,
                price=rng.randrange(12, 280) * 1000,
                unit="hộp" if app == "grocery" else "cái",
            )
            for i, n in enumerate(names)
        ]
        if app == "ecommerce":
            for i, o in enumerate(f["orders"]):
                o["items"] = [{"name": names[i], "quantity": rng.randint(1, 4)}]
                o["total"] = rng.randrange(100, 600) * 1000
    elif app == "recipes":
        names = rng.sample(FOODS, 2)
        for i, r in enumerate(f["recipes"]):
            r["name"] = rng.choice(("cháo", "súp", "bánh")) + " " + names[i]
            r["ingredients"] = [
                {"name": names[i], "quantity": rng.randrange(80, 401, 20), "unit": "g"}
            ]
            r["servings"] = rng.randint(2, 5)
    elif app == "parking":
        f["lots"][0].update(
            name="Bãi " + place,
            area=place,
            price_per_hour=rng.randrange(8, 35) * 1000,
            available_spots=rng.randint(1, 20),
        )
        f["sessions"][0]["hours"] = rng.randint(1, 5)
    elif app == "public_transit":
        values["origin"] = "Trạm " + rng.choice(PLACES)
        values["destination"] = "Bến " + rng.choice(PLACES).removeprefix("Bến ")
        r = f["routes"][0]
        r.update(
            name="Tuyến " + rng.choice(PLACES),
            stops=[values["origin"], values["destination"]],
            fare=rng.randrange(5, 16) * 1000,
        )
        f["departures"][0].update(
            stop=values["origin"],
            time=f"{rng.randint(8, 9):02d}:{rng.choice((10, 20, 30, 40, 50))}",
        )
        f["card_balance"] = rng.randrange(3, 50) * 1000
    elif app == "pantry":
        names = rng.sample(FOODS, 2)
        for i, r in enumerate(f["items"]):
            r.update(
                name=names[i] + " " + rng.choice(QUALITIES), stock=rng.randint(7, 30)
            )
    elif app == "train_bus_tickets":
        f["trips"][0].update(
            origin=origin,
            destination=destination,
            date=values["day"].isoformat(),
            type=rng.choice(("bus", "train")),
            price=rng.randrange(70, 700) * 1000,
            seats_left=rng.randint(7, 28),
        )
        f["bookings"][0]["seats"] = rng.randint(1, 4)
    elif app == "event_tickets":
        names = rng.sample(PLACES, 2)
        for i, r in enumerate(f["events"]):
            r.update(
                name=rng.choice(("Đêm nhạc", "Vở kịch", "Hòa tấu")) + " " + names[i],
                price=rng.randrange(10, 70) * 10000,
                available=rng.randint(8, 70),
            )
    elif app == "stocks":
        for r in f["quotes"] + f["holdings"]:
            r.update(symbol=values["symbol"], price=values["price"])
        f["holdings"][0]["quantity"] = rng.randint(20, 50) * 10
        values["q"] = rng.randint(1, 9) * 10
    elif app == "translator":
        # Invented literal pairs diversify content as well as the command frame.
        n = rng.randint(2, 20)
        pairs = TRANSLATIONS + [
            (f"Tôi mang theo {n} chiếc bút", f"I brought {n} pens"),
            (f"Tôi có {n} quyển vở", f"I have {n} notebooks"),
            (f"Chúng tôi cần {n} chiếc ghế", f"We need {n} chairs"),
            (f"Có {n} quả cam trong giỏ", f"There are {n} oranges in the basket"),
            (f"Hẹn gặp lại sau {n} ngày", f"See you in {n} days"),
            (f"Tôi mua {n} tấm vé", f"I bought {n} tickets"),
            (f"Tôi đi bộ {n} phút mỗi ngày", f"I walk for {n} minutes every day"),
            (f"Đặt {n} chiếc cốc lên bàn", f"Put {n} cups on the table"),
        ]
        f["dictionary"] = [
            {"text": text, "to_lang": "en", "translation": translation}
            for text, translation in rng.sample(pairs, 2)
        ]
    elif app == "habit_tracker":
        names = rng.sample(HABITS, 2)
        for i, r in enumerate(f["habits"]):
            r.update(
                name=names[i],
                streak=rng.randint(0, 15),
                last_logged=(today - timedelta(days=3)).isoformat(),
            )
        values["day"] = today - rng.choice((timedelta(0), timedelta(days=1)))
    return state, context, values


def goal(app, tool, state, v, index=0):
    """Typed goal, selectors and retrieval; no Vietnamese request is consumed."""
    f = state[app]
    q = v["q"]
    fields = {}
    reads = []
    args = {}
    record = None
    if app in ("grocery", "ecommerce"):
        record = f["products"][index]
        fields["item"] = record["name"]
        if tool.endswith("search"):
            args = {"query": record["name"]}
        elif tool.endswith("add_to_cart"):
            args = {"product_id": record["id"], "quantity": q}
            reads = [call(app + ".search", query=record["name"])]
        elif tool.endswith("checkout"):
            args = {"address": v["address"]}
            if app == "ecommerce":
                args["payment"] = v["payment"]
        elif tool.endswith("order_status"):
            args = {}
        else:
            record = f["orders"][1 if tool.endswith("request_return") else 0]
            fields["item"] = record["items"][0]["name"]
            args = {"order_id": record["id"]}
            reads = [call("ecommerce.order_status")]
            if tool.endswith("request_return"):
                args["reason"] = v["reason"]
    elif app == "recipes":
        record = f["recipes"][index]
        fields["item"] = record["name"]
        if tool.endswith("search"):
            args = {"query": record["name"], "servings": q}
        else:
            args = {"recipe_id": record["id"]}
            reads = [call("recipes.search", query=record["name"])]
    elif app == "parking":
        record = f["lots"][0]
        if tool.endswith("find"):
            args = {"near": v["place"]}
        elif tool.endswith("reserve"):
            args = {
                "lot_id": record["id"],
                "from_time": v["day"].isoformat()
                + f"T{v['hour']:02d}:{v.get('minute', 0):02d}:00+07:00",
                "hours": q,
            }
            reads = [call("parking.find", near=v["place"])]
        elif tool.endswith("end_session"):
            record = f["sessions"][0]
            args = {"session_id": record["id"]}
            reads = [call("parking.list_sessions")]
    elif app == "public_transit":
        if tool.endswith("find_routes"):
            args = {"origin": v["origin"], "destination": v["destination"]}
        elif tool.endswith("next_departures"):
            args = {"stop": v["origin"]}
        else:
            args = {"amount": v["amount"]}
    elif app == "pantry":
        record = f["items"][index]
        fields["item"] = record["name"]
        if tool.endswith("consume"):
            args = {"item_id": record["id"], "quantity": q}
            reads = [call("pantry.list_items")]
    elif app == "train_bus_tickets":
        record = f["trips"][0]
        fields["vehicle"] = "xe khách" if record["type"] == "bus" else "tàu"
        search = call(
            "train_bus_tickets.search",
            origin=record["origin"],
            destination=record["destination"],
            date=record["date"],
            type=record["type"],
        )
        if tool.endswith("search"):
            args = search["arguments"]
        elif tool.endswith("book"):
            args = {"trip_id": record["id"], "seats": q}
            reads = [search]
        elif tool.endswith("cancel"):
            record = f["bookings"][0]
            args = {"booking_id": record["id"]}
            reads = [call("train_bus_tickets.my_bookings")]
    elif app == "event_tickets":
        record = f["events"][index]
        fields["item"] = record["name"]
        if tool.endswith("search"):
            args = {"query": record["name"]}
        else:
            args = {"event_id": record["id"], "quantity": q}
            reads = [call("event_tickets.search", query=record["name"])]
    elif app == "stocks":
        record = f["quotes"][0]
        if tool.endswith("get_quote"):
            args = {"symbol": v["symbol"]}
        elif tool.endswith("place_order"):
            args = {"symbol": v["symbol"], "side": v["side"], "quantity": q}
        elif tool.endswith("set_price_alert"):
            args = {
                "symbol": v["symbol"],
                "price": v["price"],
                "direction": v["direction"],
            }
    elif app == "translator":
        record = f["dictionary"][index]
        args = {"text": record["text"], "to_lang": "en"}
        fields.update(text=record["text"], language="Anh")
    elif app == "habit_tracker":
        record = f["habits"][index]
        fields["item"] = record["name"]
        if tool.endswith("log"):
            args = {"habit_id": record["id"], "date": v["day"].isoformat()}
            reads = [call("habit_tracker.list_habits")]
    return {
        "tool": tool,
        "args": args,
        "reads": reads,
        "fields": fields,
        "record": record,
    }


ACTION = {
    "grocery": "add_to_cart",
    "recipes": "save",
    "parking": "reserve",
    "public_transit": "topup_card",
    "pantry": "consume",
    "train_bus_tickets": "book",
    "ecommerce": "add_to_cart",
    "event_tickets": "book",
    "stocks": "place_order",
    "translator": "translate",
    "habit_tracker": "log",
}
LOOKUP = {
    "grocery": "search",
    "recipes": "search",
    "parking": "find",
    "public_transit": "find_routes",
    "pantry": "list_items",
    "train_bus_tickets": "search",
    "ecommerce": "search",
    "event_tickets": "search",
    "stocks": "get_quote",
    "translator": "translate",
    "habit_tracker": "list_habits",
}


def spoken_fields(v, g, rng, relative=False):
    day = v["day"]
    today = v["today"]
    delta = (day - today).days
    daytext = f"{day.day}/{day.month}/{day.year}"
    if relative or rng.random() < 0.4:
        if delta in (-1, 0, 1, 2):
            daytext = {-1: "hôm qua", 0: "hôm nay", 1: "ngày mai", 2: "ngày mốt"}[delta]
        elif delta > 0:
            daytext = f"{num(delta, rng)} ngày nữa"
    daytext = v.get("spoken_day", daytext)
    clock = v.get("spoken_clock", f"{v['hour']} giờ")
    return {
        **v,
        **g["fields"],
        "q": num(v["q"], rng),
        "amount": str(v["amount"]),
        "price": str(v["price"]),
        "day": daytext,
        "when": f"{clock} {daytext}",
        "side": "mua" if v["side"] == "buy" else "bán",
        "price_kind": "theo giá thị trường",
        "direction": "vượt" if v["direction"] == "above" else "xuống dưới",
        "payment": {
            "cod": "trả tiền khi nhận hàng",
            "ewallet": "trả bằng ví điện tử",
            "bank": "chuyển khoản ngân hàng",
        }[v["payment"]],
        "reason": {
            "damaged": "hàng bị vỡ",
            "wrong_item": "giao sai hàng",
            "changed_mind": "tôi đổi ý không cần nữa",
            "other": "lý do khác",
        }[v["reason"]],
        "delivery": "",
    }


def make_row(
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
    import sys

    from c_synth_intake import PACK

    sys.path.insert(0, str(PACK))
    from synthlib import SPECS, canonical, make_env

    rng = random.Random(seed)
    state, ctx, v = fixture(templates or blueprints(catalog), app, sid, rng)
    bank = banks[app]
    if family == "date_time" and bank.get("spoken_time"):
        from c_synth_time import configure

        v = configure(v, bank, seed)
    if family == "conditions" and bank.get("selection_phrases") and rng.random() < 0.6:
        from c_synth_selection import choice_row

        return choice_row(state, ctx, v, bank, app, sid, seed, rng)
    tools = list(bank["tools"])
    history = []
    read_uses = []
    target = app + "." + ACTION[app]
    if family in ("single", "mixed"):
        target = rng.choice(tools)
        if target_tool is not None:
            if target_tool not in tools:
                raise ValueError("Target tool must belong to the selected app")
            target = target_tool
    elif target_tool is not None:
        raise ValueError("Tool coverage overrides apply only to single/mixed families")
    if family == "date_time" and app == "grocery":
        target = "grocery.checkout"
    if family == "conditions" and app == "translator":
        target = "translator.translate"
    if (
        family in ("lookup_act", "history_correction")
        and app in ("ecommerce", "parking", "train_bus_tickets")
        and not paired
        and rng.random() < 0.35
    ):
        target = rng.choice(
            {
                "ecommerce": ["ecommerce.cancel_order", "ecommerce.request_return"],
                "parking": ["parking.end_session"],
                "train_bus_tickets": ["train_bus_tickets.cancel"],
            }[app]
        )
    if target.endswith("checkout"):
        product = state[app]["products"][0]
        state[app]["cart"] = [
            {
                "product_id": product["id"],
                "name": product["name"],
                "price": product["price"],
                "quantity": v["q"],
            }
        ]
    g = goal(app, target, state, v)
    fields = spoken_fields(v, g, rng, relative=family == "date_time")
    if family == "date_time" and app == "grocery":
        g["args"]["delivery_time"] = (
            v["day"].isoformat() + f"T{v['hour']:02d}:{v.get('minute', 0):02d}:00+07:00"
        )
        fields["delivery"] = f", vào {fields['when']}"

    def say(g, fs=None):
        words = dict(fs or spoken_fields(v, g, rng))
        words["serving_clause"] = (
            " cho " + str(words["q"]) + " người" if "servings" in g["args"] else ""
        )
        text = rng.choice(bank["tools"][g["tool"]]).format(**words)
        text = re.sub(r"^(?:Ờ|À), ", "", text)
        text = re.sub(r" (?:nha|giùm mình nhé|nghen|dùm tôi với)\.$", ".", text)
        text = text.replace("ngày ngày ", "ngày ")
        text = re.sub(
            r"\bngày ((?:\d+|một|hai|ba|bốn|năm|sáu|bảy) ngày nữa)", r"\1", text
        )
        return text[0].upper() + text[1:]

    request = say(g, fields)
    calls = g["reads"] + [call(g["tool"], **g["args"])]
    wrapper = {
        "request": request,
        "second": "",
        "lookup": "",
        "predicate": "",
        "missing": "",
        "topic": TOPICS[app],
    }
    row = {
        "id": sid,
        "audio_text": "",
        "context": ctx,
        "history": history,
        "environment": state,
        "label": {"tool_calls": []},
        "meta": {
            "source": "C",
            "app": app,
            "family": family,
            "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history",
            "read_uses": read_uses,
        },
    }
    if "temporal_variant" in v:
        row["meta"]["temporal_variant"] = v["temporal_variant"]

    def report(i, why):
        read_uses.append({"call": i, "purpose": "report", "explanation": why})

    def apply(c):
        return env.call(c["name"], copy.deepcopy(c["arguments"]))

    env = make_env(row)

    def remember(prior, utterance):
        results = []
        for c in prior:
            result = apply(c)
            if not result.get("ok") or result.get("done") is False:
                raise ValueError(result)
            results.append(copy.deepcopy(result))
        history.extend(
            [
                {"role": "user", "audio_text": utterance},
                {
                    "role": "assistant",
                    "text": "Đây là thông tin mình vừa tra được.",
                    "tool_calls": copy.deepcopy(prior),
                    "tool_results": results,
                },
            ]
        )

    # Historical results establish opaque IDs; current labels never repeat them.
    if family == "single" and g["reads"]:
        rg = goal(app, app + "." + LOOKUP[app], state, v)
        # Cancellation/return retrieval is a different read family.
        rg["tool"] = g["reads"][0]["name"]
        rg["args"] = g["reads"][0]["arguments"]
        remember(g["reads"], say(rg))
        calls = calls[len(g["reads"]) :]
    correction_slots = []
    if family == "history_correction":
        prior = g["reads"]
        if not prior:
            rg = goal(
                app,
                app + "." + LOOKUP[app],
                state,
                v,
                index=1 if app == "translator" else 0,
            )
            prior = [call(rg["tool"], **rg["args"])]
        else:
            rg = goal(app, prior[0]["name"], state, v)
            rg["args"] = prior[0]["arguments"]
        remember(prior, say(rg))
        oldq = v["q"] + 1
        history += [
            {
                "role": "user",
                "audio_text": (
                    f"Mình còn cân nhắc số lượng {oldq}, chưa làm nhé."
                    if any(k in g["args"] for k in ("quantity", "seats", "hours"))
                    else "Mình đang suy nghĩ, đừng thực hiện gì vội nhé."
                ),
            },
            {"role": "assistant", "text": "Mình chờ bạn chốt yêu cầu."},
        ]
        calls = [call(g["tool"], **g["args"])]
        row["meta"]["contrast"] = (
            "known_history_id_no_read"
            if g["reads"]
            else "history_then_current_correction"
        )
        if (
            target == app + "." + ACTION[app]
            and bank.get("history_references")
            and rng.random() < 0.7
        ):
            wrapper["request"] = rng.choice(bank["history_references"]).format(**fields)
            row["meta"]["history_reference"] = (
                "first_list_item"
                if app in ("pantry", "habit_tracker")
                else "sole_result"
            )
        quantity_key = next(
            (key for key in ("quantity", "seats", "hours") if key in g["args"]),
            None,
        )
        if quantity_key is not None and bank.get("quantity_corrections"):
            current = g["args"][quantity_key]
            row["meta"]["quantity_correction"] = {
                "field": quantity_key,
                "previous": oldq,
                "current": current,
            }
            wrapper["request"] = rng.choice(bank["quantity_corrections"]).format(
                old_q=oldq,
                new_q=fields["q"],
                unit=bank["quantity_unit"],
                request=wrapper["request"],
            )
            correction_slots = [
                str(oldq),
                str(current),
                fields["q"],
                bank["quantity_unit"],
                *bank["correction_logic_words"],
            ]
    if family == "lookup_act":
        if not g["reads"]:
            rg = goal(app, app + "." + LOOKUP[app], state, v)
            calls = [call(rg["tool"], **rg["args"])] + calls
            wrapper["lookup"] = say(rg)
            report(0, "Explicitly requested lookup before action.")
        else:
            rg = goal(app, g["reads"][0]["name"], state, v)
            rg["args"] = g["reads"][0]["arguments"]
            wrapper["lookup"] = say(rg)
        row["meta"]["contrast"] = "unknown_id_read_first"
    if family == "conditions":
        # Numeric/exclusion predicates are evaluated over actual replay results.
        rg = goal(app, app + "." + LOOKUP[app], state, v)
        if app == "recipes":
            # Inspect the existing serving count; requesting scaling would make
            # the capacity predicate tautologically true.
            rg["args"].pop("servings", None)
        read = call(rg["tool"], **rg["args"])
        probe = copy.deepcopy(apply(read))
        if app == "translator":
            calls = [call(g["tool"], **g["args"])]
            # Excluding a language is a present constraint, not a future trigger.
            # Generic conditional wrappers make the time of the request ambiguous.
            row["meta"]["condition_kind"] = "direct_language_exclusion_v2"
        else:
            settings = {
                "grocery": (
                    ["products", 0, "in_stock"],
                    "eq",
                    True,
                    "mặt hàng còn bán",
                ),
                "recipes": (
                    ["recipes", 0, "servings"],
                    "gte",
                    v["q"],
                    "khẩu phần công thức đủ cho " + fields["q"] + " người",
                ),
                "parking": (
                    ["lots", 0, "available_spots"],
                    "gte",
                    1,
                    "bãi còn chỗ trống",
                ),
                "public_transit": (
                    ["routes", 0, "fare"],
                    "gte",
                    rng.randrange(5, 16) * 1000,
                    "",
                ),
                "pantry": (
                    ["items", 0, "stock"],
                    "gte",
                    v["q"],
                    "trong tủ còn ít nhất "
                    + fields["q"]
                    + " gói "
                    + g["fields"].get("item", ""),
                ),
                "train_bus_tickets": (
                    ["trips", 0, "seats_left"],
                    "gte",
                    v["q"],
                    "chuyến còn ít nhất " + fields["q"] + " chỗ",
                ),
                "ecommerce": (
                    ["products", 0, "in_stock"],
                    "eq",
                    True,
                    "mặt hàng còn bán",
                ),
                "event_tickets": (
                    ["events", 0, "available"],
                    "gte",
                    v["q"],
                    "còn đủ " + fields["q"] + " vé",
                ),
                "stocks": (
                    ["quote", "price"],
                    "gte",
                    v["price"] + rng.choice((-1000, 1000)),
                    "",
                ),
                "habit_tracker": (
                    ["habits", 0, "name"],
                    "eq",
                    g["fields"].get("item", ""),
                    "danh sách có đúng thói quen " + g["fields"].get("item", ""),
                ),
            }
            path, op, threshold, predicate = settings[app]
            price_gate = bool(bank.get("price_conditions")) and app in PRICE_PATHS
            price_gate = price_gate and rng.random() < 0.5
            if price_gate:
                path, op = PRICE_PATHS[app], "gte"
                actual_price = probe
                for key in path:
                    actual_price = actual_price[key]
                # Includes equality so the strict upper bound is exercised.
                threshold = actual_price + rng.choice((-1000, 0, 1000))
                item = g["fields"].get("item", "")
                price_subject = {
                    "grocery": "giá mỗi hộp " + item,
                    "ecommerce": "giá mỗi cái " + item,
                    "parking": "phí một giờ ở bãi " + v["place"],
                    "train_bus_tickets": "giá một ghế của chuyến vừa tìm",
                    "event_tickets": "giá một vé " + item,
                    "stocks": "giá mã " + v["symbol"],
                    "public_transit": "giá vé tuyến vừa tìm",
                }[app]
                predicate = rng.choice(bank["price_conditions"]).format(
                    price_subject=price_subject, limit=threshold
                )
                row["meta"]["condition_kind"] = "strict_unit_price_ceiling"
            # Half the capacity/stock cases deliberately fail, exercising read-stop.
            if (
                not price_gate
                and app
                in (
                    "grocery",
                    "ecommerce",
                    "parking",
                    "pantry",
                    "train_bus_tickets",
                    "event_tickets",
                )
                and rng.random() < 0.5
            ):
                key = {
                    "grocery": ("products", "in_stock"),
                    "ecommerce": ("products", "in_stock"),
                    "parking": ("lots", "available_spots"),
                    "pantry": ("items", "stock"),
                    "train_bus_tickets": ("trips", "seats_left"),
                    "event_tickets": ("events", "available"),
                }[app]
                state[app][key[0]][0][key[1]] = False if op == "eq" else 0
                env = make_env(row)
                probe = copy.deepcopy(apply(read))
            value = probe
            for key in path:
                value = value[key]
            decision = value == threshold if op == "eq" else value >= threshold
            action_allowed = not decision if price_gate else decision
            if app == "public_transit" and not price_gate:
                predicate = f"giá vé từ {threshold} đồng trở lên"
            if app == "stocks" and not price_gate:
                predicate = f"giá mã {v['symbol']} từ {threshold} đồng trở lên"
            calls = [read] + ([call(g["tool"], **g["args"])] if action_allowed else [])
            read_uses.append(
                {
                    "call": 0,
                    "purpose": "condition",
                    "path": path,
                    "op": op,
                    "value": threshold,
                    "decision": decision,
                    "action_when": not price_gate,
                    "explanation": (
                        "Price at or above the strict ceiling excludes the action. "
                        "Act only when this observed gte predicate is false."
                        if price_gate
                        else "The request authorizes the action only when this predicate is true."
                    ),
                }
            )
            wrapper.update(lookup=say(rg), predicate=predicate)
            row["meta"]["condition_decision"] = action_allowed
    if family == "multi_item":
        if app in ("parking", "train_bus_tickets"):
            # Two separately named reservations; generated quantity differs.
            v2 = {**v, "q": v["q"] + 1}
            g2 = goal(app, target, state, v2)
        else:
            g2 = goal(
                app,
                target,
                state,
                v,
                index=1
                if app
                in (
                    "grocery",
                    "recipes",
                    "pantry",
                    "ecommerce",
                    "event_tickets",
                    "translator",
                    "habit_tracker",
                )
                else 0,
            )
        if app == "public_transit":
            g2["args"]["amount"] = v["amount"] + 1000
        if app == "stocks":
            g2["args"]["side"] = "sell" if v["side"] == "buy" else "buy"
        fs2 = spoken_fields(
            {
                **v,
                "q": g2["args"].get(
                    "quantity", g2["args"].get("seats", g2["args"].get("hours", v["q"]))
                ),
                "amount": g2["args"].get("amount", v["amount"]),
                "side": g2["args"].get("side", v["side"]),
            },
            g2,
            rng,
        )
        wrapper["second"] = say(g2, fs2)
        if app in ("parking", "train_bus_tickets", "public_transit"):
            wrapper["second"] = "Làm thêm một lượt riêng nữa: " + wrapper["second"]
        seen = {canonical(c) for c in calls}
        for c in g2["reads"] + [call(g2["tool"], **g2["args"])]:
            if canonical(c) not in seen:
                calls.append(c)
                seen.add(canonical(c))
        if app in ("parking", "train_bus_tickets"):
            key = "available_spots" if app == "parking" else "seats_left"
            field = "lots" if app == "parking" else "trips"
            state[app][field][0][key] = 50
    if family == "ask":
        slots = {
            "grocery": ("quantity", "số hộp"),
            "recipes": ("recipe_id", "món nào"),
            "parking": ("hours", "mấy giờ"),
            "public_transit": ("amount", "số tiền"),
            "pantry": ("quantity", "số gói"),
            "train_bus_tickets": ("seats", "số ghế"),
            "ecommerce": ("quantity", "số cái"),
            "event_tickets": ("quantity", "số vé"),
            "stocks": ("quantity", "số cổ phiếu"),
            "translator": ("to_lang", "tiếng nào"),
            "habit_tracker": ("date", "ngày nào"),
        }
        slot, desc = slots[app]
        missing_fields = copy.deepcopy(fields)
        if slot in ("quantity", "seats", "hours"):
            missing_fields["q"] = "một số"
        if slot == "amount":
            missing_fields["amount"] = "một khoản"
        if slot == "date":
            missing_fields["day"] = "một ngày trước đây"
        if slot == "to_lang":
            missing_fields["language"] = "nước ngoài"
        if slot == "recipe_id":
            missing_fields["item"] = "một món chưa chọn"
        wrapper["missing"] = say(g, missing_fields) + f" Nhưng mình chưa chốt {desc}."
        if app == "recipes":
            wrapper["missing"] = rng.choice(
                (
                    "Mình muốn lưu công thức, chưa chọn được món cụ thể.",
                    "Cất giúp một công thức nấu ăn, nhưng món nào thì mình chưa chốt.",
                    "Lưu món ăn giúp mình với, mình còn chưa quyết định món nào.",
                    "Mình định giữ lại công thức nấu ăn mà chưa biết chọn công thức nào.",
                    "Cho mình lưu công thức nhé, còn tên món thì chưa chọn.",
                )
            )
        missing_phrasings = bank.get("missing_slots", {}).get(slot)
        if missing_phrasings:
            wrapper["missing"] = rng.choice(missing_phrasings).format(**missing_fields)
        variants = bank.get("ask_variants", [])
        if variants and rng.random() < 0.5:
            variant = rng.choice(variants)
            target, slot = variant["tool"], variant["slot"]
            if slot not in SPECS[target]["parameters"].get("required", []):
                raise ValueError(
                    "A missing-slot variant must name a required tool argument"
                )
            wrapper["missing"] = rng.choice(variant["phrases"]).format(**fields)
            row["meta"]["ask_variant"] = "required_slot_omitted"
        calls = [call("sys.ask_missing_info", tool_name=target, params=[slot])]
        row["meta"]["contrast"] = "missing_slot_ask"
        row["meta"]["missing_slot"] = slot
    if family == "empty":
        calls = []
    mixed_slots = []
    if family == "mixed" and bank.get("mixed_actions") and rng.random() < 0.8:
        from c_synth_mixed import followup

        action, wrapper["second"], mixed_slots = followup(state, ctx, bank, v, rng)
        calls.append(action)
        row["meta"]["mixed_old_tool"] = action["name"]
    # Translator read -> action is saving the real translation to an old-app note.
    elif (family == "lookup_act" and app == "translator") or family == "mixed":
        if app == "translator" and family == "lookup_act":
            calls = [call(g["tool"], **g["args"])]
            report(
                0, "Translate then save returned translation as explicitly requested."
            )
            content = g["record"]["translation"]
            title = "Bản dịch ngày " + v["today"].strftime("%d/%m")
            wrapper["lookup"] = request
            wrapper["request"] = (
                f"Lưu bản dịch vừa nhận thành ghi chú mới tên “{title}”."
            )
        else:
            title = rng.choice(
                ("Chuẩn bị ngày ", "Việc cần làm ngày ", "Nhắc mình ngày ")
            ) + v["today"].strftime("%d/%m")
            content = (
                "Chuẩn bị "
                + rng.choice(("sổ tay", "bình nước", "áo khoác", "ô đi mưa", "túi vải"))
                + " trước khi đi"
            )
            wrapper["second"] = f"Tạo ghi chú tiêu đề “{title}”, nội dung “{content}”."
        state["notes"] = {"notes": []}
        ctx["installed_apps"]["notes"] = {
            "tools": [n for n in SPECS if n.startswith("notes.")]
        }
        state["_meta"]["tools"] += ctx["installed_apps"]["notes"]["tools"]
        calls.append(call("notes.create", title=title, content=content))
    if family not in FAMILIES:
        raise ValueError(family)
    if row["meta"].get("condition_kind") == "direct_language_exclusion_v2":
        forms = bank.get("language_exclusions", [
            "{request} Chỉ dịch sang tiếng Anh, không dịch sang tiếng Pháp."
        ])
        row["audio_text"] = rng.choice(forms).format(**wrapper)
    else:
        row["audio_text"] = rng.choice(bank["families"][family]).format(**wrapper)
    row["audio_text"] = re.sub(
        r"\. (nha|nghen|giùm mình nhé|dùm tôi với)", r" \1", row["audio_text"]
    )
    row["audio_text"] = re.sub(
        r"\b(nha|nghen|nhé)(?: (?:nha|nghen|nhé))+", r"\1", row["audio_text"]
    )
    row["audio_text"] = re.sub(
        r"^(?:À|Ờ), (à|ờ) ", lambda m: m[1].upper() + " ", row["audio_text"]
    )
    row["audio_text"] = row["audio_text"][0].upper() + row["audio_text"][1:]
    # A read-only goal is explicitly requested, even if it doesn't feed a write.
    for i, c in enumerate(calls):
        if SPECS[c["name"]].get("kind") == "read" and not any(
            x["call"] == i for x in read_uses
        ):
            report(
                i,
                "Explicit lookup in the user request or identifier retrieval for its next action.",
            )
    row["label"]["tool_calls"] = calls
    env = make_env(row)
    for t in history:
        for c in t.get("tool_calls", []):
            apply(c)
    results = []
    for c in calls:
        checked = env.validate(c["name"], c["arguments"])
        if not checked["ok"]:
            raise ValueError(checked)
        result = apply(c)
        if not result.get("ok") or result.get("done") is False:
            raise ValueError((sid, c, result))
        results.append(copy.deepcopy(result))
    row["label"]["tool_results"] = results
    row["state_hash_final"] = env.get_state_hash()
    row["meta"]["target_tool"] = target
    row["meta"]["locked_spoken_slots"] = (
        [str(value) for key, value in fields.items() if key not in {"today", "day"}]
        + mixed_slots
        + correction_slots
    )
    from c_synth_minimality import prune_multi_item_reads

    return prune_multi_item_reads(row)
