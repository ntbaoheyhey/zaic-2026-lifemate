"""Optional order-status scope over program-invented U2 shopping fixtures."""

from __future__ import annotations

import copy
import random

from v19_synthetic import call


def make_row(
    catalog, banks, app, sid, seed, templates, *, selected_only,
    found, fixture_sid=None, wording_seed=None,
):
    from c_synth_scenarios import fixture, num
    from synthlib import SPECS, make_env

    if app != "ecommerce" or type(found) is not bool or type(selected_only) is not bool:
        raise ValueError("Order scope requires ecommerce and boolean scope/existence")
    spec = SPECS["ecommerce.order_status"]["parameters"]
    if spec.get("required") or spec["properties"]["order_id"]["type"] != "string":
        raise ValueError("Order identifier must remain an optional string")
    fixture_sid = fixture_sid or sid
    state, context, values = fixture(templates, app, fixture_sid, random.Random(seed))
    product = state[app]["products"][0]
    quantity = values["q"]
    rng = random.Random(seed ^ 0xC370)
    # IDs are invented independently of wording and visible in the request.
    target_id = f"DH{seed:07d}"
    orders = [
        {"id": target_id + ("" if i == 0 else f"-{i}"),
         "status": status,
         "items": [{"name": product["name"] if i == 0 else state[app]["products"][1]["name"],
                    "quantity": quantity if i == 0 else i + 1}],
         "total": product["price"] * (quantity if i == 0 else i + 1)}
        for i, status in enumerate((rng.choice(("placed", "shipping", "delivered")),
                                    "cancelled", "shipping"))
    ]
    requested_id = target_id if found else target_id + "-9"
    rng.shuffle(orders)
    state[app]["orders"] = orders
    arguments = {"order_id": requested_id} if selected_only else {}
    # Solve the scope before selecting a sentence. An absent ID still calls
    # the requested read; it never invents a write or an unnecessary question.
    expected = [o for o in orders if not selected_only or o["id"] == requested_id]
    config = banks[app]["order_status_scope"]
    words = random.Random((seed if wording_seed is None else wording_seed) ^ 0xC371)
    fields = {"item": product["name"], "q": num(quantity, words), "order_id": requested_id}
    text = words.choice(config["selected" if selected_only else "all"]).format(**fields)
    row = {
        "id": sid, "audio_text": text, "context": context,
        "environment": state, "history": [],
        "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C", "app": app, "family": "single", "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history", "target_tool": "ecommerce.order_status",
            "contrast_group": "order-scope-" + fixture_sid,
            "order_status_scope": {"selected_only": selected_only, "found": found,
                                   "fixture_id": fixture_sid, "requested_id": requested_id},
            "read_uses": [{"call": 0, "purpose": "report", "explanation":
                           "Report all orders or exactly the explicitly named order, with no state mutation."}],
            "locked_spoken_slots": [*map(str, fields.values()), *config["logic_words"]],
        },
    }
    env = make_env(row)
    before = copy.deepcopy(env.get_state())
    action = call("ecommerce.order_status", **arguments)
    checked = env.validate(action["name"], action["arguments"])
    if not checked["ok"]:
        raise ValueError(checked)
    result = env.call(action["name"], copy.deepcopy(action["arguments"]))
    if not result.get("ok") or result["orders"] != expected:
        raise ValueError("Observed order collection disagrees with the typed scope")
    if env.get_state() != before:
        raise ValueError("Order-status read must not mutate state")
    row["label"] = {"tool_calls": [action], "tool_results": [result]}
    row["state_hash_final"] = env.get_state_hash()
    return row
