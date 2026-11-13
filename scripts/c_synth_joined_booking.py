"""Resolve route-specific cancellations by joining two observed tool results."""

from __future__ import annotations

import copy
import random
from datetime import timedelta

from v19_synthetic import call

CASES = ("mixed", "none_confirmed", "no_matching_trip", "no_matching_booking", "multiple")


def make_row(catalog, banks, app, sid, seed, templates, *, case=None, known=None):
    from c_synth_scenarios import fixture, num
    from synthlib import make_env

    if app != "train_bus_tickets":
        raise ValueError("The trip-to-booking join is specific to train_bus_tickets")
    rng = random.Random(seed)
    state, context, values = fixture(templates, app, sid, rng)
    original = copy.deepcopy(state[app]["trips"][0])
    case = case or CASES[(seed // 2) % len(CASES)]
    if case not in CASES:
        raise ValueError("Unknown joined-booking scenario")
    use_history = bool(seed % 2) if known is None else known
    query = {key: original[key] for key in ("origin", "destination", "date", "type")}
    other_city = next(
        city
        for city in ("Huế", "Hà Nội", "Đà Nẵng", "Cần Thơ", "Nha Trang")
        if city not in (query["origin"], query["destination"])
    )
    trips = []
    for index in range(5):
        trip = copy.deepcopy(original)
        trip.update(
            id=sid + f"-trip-{index}",
            depart=f"{9 + index:02d}:00",
            arrive=f"{11 + index:02d}:00",
        )
        trips.append(trip)
    trips[2]["destination"] = other_city
    trips[3]["date"] = (values["day"] + timedelta(days=1)).isoformat()
    trips[4]["type"] = "train" if query["type"] == "bus" else "bus"
    if case == "no_matching_trip":
        for trip in trips[:2]:
            trip["date"] = (values["day"] + timedelta(days=3)).isoformat()
    bookings = [
        {
            "id": sid + f"-booking-{index}",
            "trip_id": trips[trip_index]["id"],
            "seats": rng.randint(1, 4),
            "status": "cancelled" if index == 1 else "confirmed",
        }
        for index, trip_index in enumerate((0, 0, 1, 2, 3, 4))
    ]
    if case == "mixed":
        bookings[2]["status"] = "cancelled"
    elif case == "none_confirmed":
        for booking in bookings[:3]:
            booking["status"] = "cancelled"
    elif case == "no_matching_booking":
        bookings = bookings[3:]
    rng.shuffle(trips)
    rng.shuffle(bookings)
    state[app].update(trips=trips, bookings=bookings)
    row = {
        "id": sid,
        "audio_text": "",
        "context": context,
        "history": [],
        "environment": state,
        "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C",
            "app": app,
            "family": "conditions",
            "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history",
            "condition_kind": "observed_trip_booking_join",
            "target_tool": "train_bus_tickets.cancel",
            "join_case": case,
            "known_join_in_history": use_history,
            "read_uses": [],
        },
    }
    env = make_env(row)
    before = env.get_state_hash()
    reads = [call(app + ".search", **query), call(app + ".my_bookings")]
    observed = []
    for action in reads:
        result = copy.deepcopy(env.call(action["name"], action["arguments"]))
        if not result.get("ok") or env.get_state_hash() != before:
            raise ValueError("The requested lookup must succeed without mutation")
        observed.append(result)
    trip_ids = {trip["id"] for trip in observed[0]["trips"]}
    selected = [
        record
        for record in observed[1]["bookings"]
        if record["trip_id"] in trip_ids and record["status"] == "confirmed"
    ]
    calls = [] if use_history else copy.deepcopy(reads)
    results = [] if use_history else copy.deepcopy(observed)
    for record in selected:
        action = call(app + ".cancel", booking_id=record["id"])
        check = env.validate(action["name"], action["arguments"])
        result = copy.deepcopy(env.call(action["name"], action["arguments"]))
        if not check["ok"] or not result.get("ok") or result.get("done") is False:
            raise ValueError((check, result))
        calls.append(action)
        results.append(result)
    if (env.get_state_hash() != before) != bool(selected):
        raise ValueError("Only matched confirmed bookings may change state")
    words = random.Random(seed ^ 0xC26)
    day = values["day"]
    date_forms = [
        f"{day.day}/{day.month}/{day.year}",
        f"{num((day - values['today']).days, words)} ngày nữa",
    ]
    fields = {
        "origin": query["origin"],
        "destination": query["destination"],
        "date": words.choice(date_forms),
        "vehicle": "xe khách" if query["type"] == "bus" else "tàu",
    }
    config = banks[app]["joined_booking"]
    row["audio_text"] = words.choice(
        config["known" if use_history else "unknown"]
    ).format(**fields)
    if use_history:
        row["history"] = [
            {"role": "user", "audio_text": config["history_request"].format(**fields)},
            {
                "role": "assistant",
                "text": "Đây là các chuyến phù hợp và danh sách vé đã đặt của bạn.",
                "tool_calls": reads,
                "tool_results": observed,
            },
        ]
    else:
        row["meta"]["read_uses"] = [
            {
                "call": index,
                "purpose": "report",
                "explanation": "Both trip results and existing bookings are explicitly requested; their observed trip IDs determine which confirmed bookings may be cancelled.",
            }
            for index in range(2)
        ]
    row["label"].update(tool_calls=calls, tool_results=results)
    row["state_hash_final"] = env.get_state_hash()
    row["meta"].update(
        condition_decision=bool(selected),
        matched_confirmed_bookings=len(selected),
        locked_spoken_slots=[*fields.values(), *config["logic_words"]],
    )
    return row
