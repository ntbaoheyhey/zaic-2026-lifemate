"""Checkout contrasts use catalog optionality and the runtime's exact defaults."""

from __future__ import annotations

import copy
import random

from v19_synthetic import call


def make_row(
    catalog, banks, app, sid, seed, templates, *, explicit,
    fixture_sid=None, wording_seed=None,
):
    from c_synth_scenarios import fixture, goal, spoken_fields
    from synthlib import SPECS, make_env

    if app not in ("grocery", "ecommerce"):
        raise ValueError("Only the two catalog checkout tools have this scenario")
    fixture_sid = fixture_sid or sid
    state, context, values = fixture(templates, app, fixture_sid, random.Random(seed))
    product = state[app]["products"][0]
    state[app]["cart"] = [{
        "product_id": product["id"], "name": product["name"],
        "price": product["price"], "quantity": values["q"],
    }]
    target = app + ".checkout"
    if SPECS[target]["parameters"].get("required"):
        raise ValueError("Omitted checkout fields must be optional in the catalog")
    typed = goal(app, target, state, values)
    # Choose arguments before wording. Omission must remain omission, not null
    # or an invented address copied from a different order.
    arguments = copy.deepcopy(typed["args"]) if explicit else {}
    wording = random.Random((seed if wording_seed is None else wording_seed) ^ 0xC320)
    fields = spoken_fields(values, typed, wording)
    config = banks[app]["optional_checkout"]
    mode = "explicit" if explicit else "defaults"
    row = {
        "id": sid,
        "audio_text": wording.choice(config[mode]).format(**fields),
        "context": context,
        "environment": state,
        "history": [],
        "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C", "app": app, "family": "single", "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history", "read_uses": [],
            "target_tool": target,
            "contrast_group": "optional-" + fixture_sid,
            "optional_checkout": {
                "explicit": explicit, "fixture_id": fixture_sid,
                "provided_slots": sorted(arguments),
            },
            "locked_spoken_slots": [
                str(fields[k]) for k in ("item", "q", "address", "payment")
            ] + config["logic_words"],
        },
    }
    env = make_env(row)
    before = env.get_state_hash()
    action = call(target, **arguments)
    check = env.validate(action["name"], action["arguments"])
    if not check["ok"]:
        raise ValueError(check)
    result = env.call(action["name"], copy.deepcopy(action["arguments"]))
    if not result.get("ok") or result.get("done") is False:
        raise ValueError(result)
    if env.get_state_hash() == before or env.get_state()[app]["cart"]:
        raise ValueError("Checkout must create an order and empty the cart")
    row["label"] = {"tool_calls": [action], "tool_results": [result]}
    row["state_hash_final"] = env.get_state_hash()
    return row
