"""Use observed recipe directions and saved status before a conditional save."""

from __future__ import annotations

import copy
import random

from v19_synthetic import call

CASES = ("eligible", "excluded_equipment", "already_saved")
EQUIPMENT = ("lò nướng", "nồi chiên", "máy xay", "bếp than", "lò vi sóng")


def make_row(catalog, banks, app, sid, seed, templates, *, family, case=None, known=None):
    from c_synth_scenarios import fixture
    from synthlib import make_env

    if app != "recipes" or family not in ("lookup_act", "history_correction", "conditions"):
        raise ValueError("Recipe detail guards require recipes and a supported family")
    case = case or CASES[seed % len(CASES)]
    if case not in CASES:
        raise ValueError("Unknown recipe detail boundary")
    known = family == "history_correction" if known is None else known
    state, context, _ = fixture(templates, app, sid, random.Random(seed))
    rng = random.Random(seed ^ 0xC500)
    target, unrelated = state[app]["recipes"]
    name, recipe_id = target["name"], target["id"]
    equipment = rng.choice(EQUIPMENT)
    target["steps"] = [
        "Rửa sạch và sơ chế nguyên liệu.",
        {
            "máy xay": "Cho nguyên liệu vào máy xay rồi xay nhuyễn.",
            "bếp than": "Đặt nồi lên bếp than rồi nấu chín nguyên liệu.",
        }.get(equipment, f"Cho nguyên liệu vào {equipment} để làm chín.")
        if case == "excluded_equipment" else "Cho nguyên liệu vào nồi rồi nấu trên bếp điện.",
        "Bày món ăn ra đĩa.",
    ]
    # An unrelated saved recipe must not suppress saving the requested one.
    state[app]["saved"] = [{"id": sid + "-saved-other", "recipe_id": unrelated["id"]}]
    if case == "already_saved":
        state[app]["saved"].append({"id": sid + "-saved-target", "recipe_id": recipe_id})
    rng.shuffle(state[app]["recipes"])
    row = {
        "id": sid, "audio_text": "", "context": context, "history": [],
        "environment": state, "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C", "app": app, "family": family, "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history", "target_tool": "recipes.save",
            "recipe_detail_guard": {"case": case, "known": known,
                                    "name": name, "excluded_equipment": equipment},
            "read_uses": [],
        },
    }
    env = make_env(row)
    before = copy.deepcopy(env.get_state())
    lookup = call("recipes.search", query=name)
    matches = copy.deepcopy(env.call(lookup["name"], lookup["arguments"]))
    candidates = [r for r in matches.get("recipes", []) if r["name"] == name]
    if not matches.get("ok") or len(candidates) != 1:
        raise ValueError("The invented recipe name must resolve uniquely")
    if "steps" in candidates[0] or "saved" in candidates[0]:
        raise ValueError("The detail guard must need information absent from search")
    detail = call("recipes.get", recipe_id=candidates[0]["id"])
    observed = copy.deepcopy(env.call(detail["name"], detail["arguments"]))
    if not observed.get("ok") or env.get_state() != before:
        raise ValueError("Recipe lookups must succeed without mutation")
    uses_equipment = any(equipment.casefold() in step.casefold()
                         for step in observed["recipe"]["steps"])
    decision = not uses_equipment and not observed["saved"]
    calls, results = ([], []) if known else ([lookup, detail], [matches, observed])
    if not known:
        row["meta"]["read_uses"] = [
            {"call": 0, "purpose": "report", "explanation":
             "Resolve the requested recipe name to its ID before opening its directions."},
            {"call": 1, "purpose": "report", "explanation":
             "Open the requested directions and determine excluded equipment and saved status."},
        ]
    if decision:
        action = call("recipes.save", recipe_id=observed["recipe"]["id"])
        check = env.validate(action["name"], action["arguments"])
        effect = copy.deepcopy(env.call(action["name"], action["arguments"]))
        if not check["ok"] or not effect.get("ok") or effect.get("already_saved"):
            raise ValueError((check, effect))
        calls.append(action)
        results.append(effect)
    after = env.get_state()
    expected = copy.deepcopy(before)
    if decision:
        added = [x for x in after[app]["saved"] if x not in before[app]["saved"]]
        if len(added) != 1 or added[0]["recipe_id"] != observed["recipe"]["id"]:
            raise ValueError("Only the requested eligible recipe may be saved")
        expected[app]["saved"].append(added[0])
    if after != expected:
        raise ValueError("Recipe detail guards must preserve every unrelated state")
    config = banks[app]["recipe_detail_guard"]
    words = random.Random(seed ^ 0xC501)
    row["audio_text"] = words.choice(config["known" if known else "unknown"]).format(
        name=name, equipment=equipment,
    )
    if known:
        row["history"] = [
            {"role": "user", "audio_text": words.choice(config["history"]).format(name=name)},
            {"role": "assistant", "text": "Đây là cách làm và tình trạng lưu công thức vừa kiểm tra.",
             "tool_calls": [lookup, detail], "tool_results": [matches, observed]},
        ]
    row["label"].update(tool_calls=calls, tool_results=results)
    row["state_hash_final"] = env.get_state_hash()
    row["meta"]["recipe_detail_guard"].update(
        uses_equipment=uses_equipment, already_saved=observed["saved"], saved_now=decision,
    )
    row["meta"]["condition_decision"] = decision
    row["meta"]["locked_spoken_slots"] = [name, equipment, *config["logic_words"]]
    return row
