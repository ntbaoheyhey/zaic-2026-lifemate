"""Close an invented parking session using only its observed identity and status."""

from __future__ import annotations

import copy
import random
from datetime import datetime, timedelta

from v19_synthetic import call


def make_row(catalog, banks, app, sid, seed, templates, *, mode):
    from c_synth_scenarios import fixture
    from synthlib import make_env

    if app != "parking" or mode not in ("lookup", "known", "completed"):
        raise ValueError("Session closure requires parking and an explicit history mode")
    state, context, values = fixture(templates, app, sid, random.Random(seed))
    typed = random.Random(seed ^ 0xC460)
    parking = state[app]
    original = copy.deepcopy(parking["lots"][0])
    lot = {**original, "name": original["name"] + f" khu {typed.randint(1, 899)}"}
    other_lot = {**original, "id": sid + "-other-lot", "name": "Bãi phụ " + values["place"]}
    parking["lots"] = [lot, other_lot]
    start = datetime.fromisoformat(context["current_time"]) - timedelta(
        hours=typed.randint(1, 3), minutes=typed.choice((0, 10, 20, 30, 40, 50))
    )
    hours = typed.randint(4, 6)
    target = {
        "id": sid + "-closure-session", "lot_id": lot["id"],
        "from_time": start.isoformat(), "hours": hours,
        "end_time": (start + timedelta(hours=hours)).isoformat(),
        "total": lot["price_per_hour"] * hours, "status": "reserved",
    }
    # A different active session and an earlier ended one at the same lot stop
    # the solver from relying on list order, the only session, or lot name alone.
    parking["sessions"] = [
        target,
        {**target, "id": sid + "-unrelated-session", "lot_id": other_lot["id"]},
        {**target, "id": sid + "-older-session", "status": "ended",
         "from_time": (start - timedelta(days=1)).isoformat(),
         "end_time": (start - timedelta(days=1) + timedelta(hours=hours)).isoformat()},
    ]
    typed.shuffle(parking["sessions"])
    config = banks[app]["session_closure"]
    fields = {"lot": lot["name"], "start": f"{start.hour} giờ {start.minute:02d} hôm nay"}
    words = random.Random(seed ^ 0xC461)
    row = {
        "id": sid, "audio_text": words.choice(config[mode]).format(**fields),
        "context": context, "environment": state, "history": [],
        "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C", "app": app,
            "family": {"lookup": "lookup_act", "known": "history_correction", "completed": "empty"}[mode],
            "seed": seed, "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history", "target_tool": "parking.end_session",
            "session_closure": {"mode": mode, "target_id": target["id"], "lot_id": lot["id"]},
            "read_uses": [], "locked_spoken_slots": [*fields.values(), *config["logic_words"]],
        },
    }
    env = make_env(row)

    def execute(action):
        checked = env.validate(action["name"], action["arguments"])
        if not checked["ok"]:
            raise ValueError(checked)
        result = copy.deepcopy(env.call(action["name"], copy.deepcopy(action["arguments"])))
        if not result.get("ok") or result.get("done") is False:
            raise ValueError(result)
        return result

    lookup = call("parking.list_sessions")
    observed = execute(lookup)
    matches = [s for s in observed["sessions"] if s["lot_name"] == fields["lot"]
               and s["from_time"] == start.isoformat()]
    if len(matches) != 1 or matches[0]["status"] != "reserved":
        raise ValueError("Invented visible selectors must resolve one active session")
    action = call("parking.end_session", session_id=matches[0]["id"])
    if mode == "lookup":
        row["label"]["tool_calls"].append(lookup)
        row["label"]["tool_results"].append(observed)
    else:
        historical_calls, historical_results = [lookup], [observed]
        historical_request = words.choice(config["history_lookup"]).format(**fields)
        reply = "Danh sách phiên đỗ xe đã có ở kết quả tra cứu."
        if mode == "completed":
            historical_request = words.choice(config["lookup"]).format(**fields)
            historical_calls.append(action)
            historical_results.append(execute(action))
            reply = "Phiên được chọn đã kết thúc."
        row["history"] = [
            {"role": "user", "audio_text": historical_request},
            {"role": "assistant", "text": reply, "tool_calls": historical_calls,
             "tool_results": historical_results},
        ]
    if mode != "completed":
        row["label"]["tool_calls"].append(action)
        row["label"]["tool_results"].append(execute(action))
    final = env.get_state()[app]
    if next(s for s in final["sessions"] if s["id"] == target["id"])["status"] != "ended":
        raise ValueError("Selected session must finish exactly once")
    if next(l for l in final["lots"] if l["id"] == lot["id"])["available_spots"] != lot["available_spots"] + 1:
        raise ValueError("Session closure must release exactly one parking space")
    for other in parking["sessions"]:
        if other["id"] != target["id"] and next(s for s in final["sessions"] if s["id"] == other["id"]) != other:
            raise ValueError("Unrequested parking sessions changed")
    row["state_hash_final"] = env.get_state_hash()
    return row
