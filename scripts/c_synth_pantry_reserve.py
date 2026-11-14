"""Record only the observed pantry quantity above a requested reserve."""

from __future__ import annotations

import copy
import random

from v19_synthetic import call

CASES = ("excess", "at_floor", "below_floor", "absent", "zero")


def make_row(catalog, banks, app, sid, seed, templates, *, family, case=None, known=None):
    from c_synth_scenarios import fixture, num
    from synthlib import make_env

    if app != "pantry" or family not in ("lookup_act", "history_correction", "conditions"):
        raise ValueError("Pantry reserve requires pantry and a supported family")
    case = case or CASES[seed % len(CASES)]
    if case not in CASES:
        raise ValueError("Unknown pantry reserve boundary")
    known = family == "history_correction" if known is None else known
    state, context, _ = fixture(templates, app, sid, random.Random(seed))
    rng = random.Random(seed ^ 0xC490)
    items = state[app]["items"]
    target = items[0]
    name, unit = target["name"], target["unit"]
    retained = rng.randint(1, 12)
    target["stock"] = {
        "excess": retained + rng.randint(1, 9),
        "at_floor": retained,
        "below_floor": rng.randrange(retained),
        "absent": 0,
        "zero": 0,
    }[case]
    if case == "absent":
        items.remove(target)
    rng.shuffle(items)
    row = {
        "id": sid, "audio_text": "", "context": context, "history": [],
        "environment": state, "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C", "app": app, "family": family, "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history", "target_tool": "pantry.consume",
            "pantry_reserve": {"case": case, "known": known, "name": name,
                               "retained_quantity": retained, "unit": unit},
            "read_uses": [],
        },
    }
    env = make_env(row)
    before = copy.deepcopy(env.get_state())
    lookup = call("pantry.list_items")
    observed = copy.deepcopy(env.call(lookup["name"], lookup["arguments"]))
    if not observed.get("ok") or env.get_state() != before:
        raise ValueError("Pantry lookup must succeed without mutation")
    matches = [item for item in observed["items"] if item["name"] == name]
    if len(matches) > 1:
        raise ValueError("The invented named pantry item must be unambiguous")
    quantity = matches[0]["stock"] if matches else 0
    consumed = max(0, quantity - retained)
    calls, results = ([], []) if known else ([lookup], [observed])
    if not known:
        row["meta"]["read_uses"] = [{
            "call": 0, "purpose": "report",
            "explanation": "The requested pantry list identifies the named item and determines its quantity above the reserve.",
        }]
    if consumed:
        action = call("pantry.consume", item_id=matches[0]["id"], quantity=consumed)
        check = env.validate(action["name"], action["arguments"])
        if not check["ok"]:
            raise ValueError(check)
        effect = copy.deepcopy(env.call(action["name"], action["arguments"]))
        if not effect.get("ok") or effect.get("done") is False:
            raise ValueError(effect)
        calls.append(action)
        results.append(effect)
    expected = copy.deepcopy(before)
    if consumed:
        next(item for item in expected[app]["items"] if item["id"] == matches[0]["id"])["stock"] = retained
    if env.get_state() != expected:
        raise ValueError("Only the named item's excess may be consumed")
    words = random.Random(seed ^ 0xC491)
    config = banks[app]["pantry_reserve"]
    spoken = num(retained, words)
    row["audio_text"] = words.choice(config["known" if known else "unknown"]).format(
        name=name, unit=unit, retained=spoken,
    )
    if known:
        row["history"] = [
            {"role": "user", "audio_text": words.choice(config["history"])},
            {"role": "assistant", "text": "Đây là danh sách đồ và lượng hiện còn trong tủ bếp.",
             "tool_calls": [lookup], "tool_results": [observed]},
        ]
    row["label"].update(tool_calls=calls, tool_results=results)
    row["state_hash_final"] = env.get_state_hash()
    row["meta"]["pantry_reserve"].update(observed_quantity=quantity, consumed_quantity=consumed)
    row["meta"]["condition_decision"] = consumed > 0
    row["meta"]["locked_spoken_slots"] = [name, unit, spoken, *config["logic_words"]]
    return row
