"""Optional route filters use invented U2 departures and exact runtime reads."""

from __future__ import annotations

import copy
import random

from v19_synthetic import call


def make_row(
    catalog, banks, app, sid, seed, templates, *, route_filter,
    match_count, fixture_sid=None, wording_seed=None,
):
    from c_synth_scenarios import fixture
    from synthlib import SPECS, make_env

    if app != "public_transit" or match_count not in (0, 1, 2):
        raise ValueError("Departure scenarios require transit and zero/one/two matches")
    spec = SPECS["public_transit.next_departures"]["parameters"]
    if set(spec.get("required", [])) != {"stop"}:
        raise ValueError("Stop must be required and route must remain optional")
    if any(spec["properties"][k]["type"] != "string" for k in ("stop", "route")):
        raise ValueError("Departure slot types must remain strings")
    fixture_sid = fixture_sid or sid
    rng = random.Random(seed ^ 0xC350)
    state, context, values = fixture(templates, app, fixture_sid, random.Random(seed))
    stop, other_stop = values["origin"], values["destination"]
    routes = [
        {"id": f"{fixture_sid}-route-{i}", "name": f"Tuyến {number}",
         "stops": [stop, other_stop], "fare": (7 + i) * 1000}
        for i, number in enumerate(rng.sample(range(100, 900), 3))
    ]
    departures = []
    for i, route in enumerate(routes):
        count = match_count if i == 0 else 2
        for j in range(count):
            departures.append({"stop": stop, "route": route["id"], "time": f"08:{10 + i * 10 + j * 5:02d}"})
        departures.append({"stop": other_stop, "route": route["id"], "time": "08:01"})
    rng.shuffle(departures)
    state[app].update(routes=routes, departures=departures)
    arguments = {"stop": stop}
    if route_filter:
        arguments["route"] = routes[0]["name"]
    # Solve the complete read goal before choosing natural wording.
    expected = [
        {**d, "route_name": next(r["name"] for r in routes if r["id"] == d["route"])}
        for d in departures
        if d["stop"] == stop and (not route_filter or d["route"] == routes[0]["id"])
    ]
    expected.sort(key=lambda d: d["time"])
    config = banks[app]["departure_routes"]
    words = random.Random((seed if wording_seed is None else wording_seed) ^ 0xC351)
    mode = "filtered" if route_filter else "all"
    row = {
        "id": sid, "audio_text": words.choice(config[mode]).format(stop=stop, route=routes[0]["name"]),
        "context": context, "environment": state, "history": [],
        "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C", "app": app, "family": "single", "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history",
            "read_uses": [{"call": 0, "purpose": "report", "explanation": "The user explicitly requests departures at this stop, optionally for one named route."}],
            "target_tool": "public_transit.next_departures",
            "contrast_group": "departure-route-" + fixture_sid,
            "departure_routes": {"route_filter": route_filter, "fixture_id": fixture_sid,
                                 "matching_route_departures": match_count, "selected_route_id": routes[0]["id"]},
            "locked_spoken_slots": [stop, routes[0]["name"], *config["logic_words"]],
        },
    }
    env = make_env(row)
    before = copy.deepcopy(env.get_state())
    action = call("public_transit.next_departures", **arguments)
    validation = env.validate(action["name"], action["arguments"])
    if not validation["ok"]:
        raise ValueError(validation)
    result = env.call(action["name"], copy.deepcopy(action["arguments"]))
    if not result.get("ok") or result["departures"] != expected:
        raise ValueError("Observed departures disagree with the typed stop/route goal")
    if env.get_state() != before:
        raise ValueError("Reading departures must not mutate any state")
    row["label"] = {"tool_calls": [action], "tool_results": [result]}
    row["state_hash_final"] = env.get_state_hash()
    return row
