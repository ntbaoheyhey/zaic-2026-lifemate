"""Translation language slots from typed goals and invented U2 dictionaries."""

from __future__ import annotations

import copy
import random

from v19_synthetic import call

DIRECTIONS = (("vi", "en"), ("vi", "ja"), ("vi", "ko"), ("vi", "zh"), ("vi", "fr"), ("en", "vi"))


def make_row(
    catalog, banks, app, sid, seed, templates, *, explicit_source,
    direction_index, fixture_sid=None, wording_seed=None,
):
    from c_synth_scenarios import fixture
    from synthlib import SPECS, make_env

    if app != "translator":
        raise ValueError("Language-slot scenarios require translator")
    spec = SPECS["translator.translate"]["parameters"]
    if "from_lang" in spec.get("required", ()):
        raise ValueError("Source language must remain optional in the catalog")
    for name in ("text", "to_lang", "from_lang"):
        if spec["properties"][name]["type"] != "string":
            raise ValueError("Translation slots must be catalog strings")
    if not 0 <= direction_index < len(DIRECTIONS):
        raise ValueError("Unknown language direction")
    source, target = DIRECTIONS[direction_index]
    config = banks[app]["translation_languages"]
    goal_rng = random.Random(seed ^ 0xC340)
    example = goal_rng.choice(config["examples"])
    fixture_sid = fixture_sid or sid
    state, context, _ = fixture(templates, app, fixture_sid, random.Random(seed))
    # The dictionary is invented fixture data, not a model-generated prediction.
    state[app]["dictionary"] = [
        {"text": example[origin], "to_lang": destination, "translation": example[destination]}
        for origin, destination in DIRECTIONS
    ]
    arguments = {"text": example[source], "to_lang": target}
    if explicit_source:
        arguments["from_lang"] = source
    # All solver slots have been fixed before selecting a spoken request.
    wording = random.Random((seed if wording_seed is None else wording_seed) ^ 0xC341)
    mode = "explicit" if explicit_source else "auto"
    fields = {
        "text": example[source], "source_language": config["names"][source],
        "target_language": config["names"][target],
    }
    row = {
        "id": sid, "audio_text": wording.choice(config[mode]).format(**fields),
        "context": context, "environment": state, "history": [],
        "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C", "app": app, "family": "single", "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history",
            "read_uses": [{"call": 0, "purpose": "report", "explanation": "The user explicitly requests this translation."}],
            "target_tool": "translator.translate",
            "contrast_group": "translation-language-" + fixture_sid,
            "translation_languages": {
                "explicit_source": explicit_source, "fixture_id": fixture_sid,
                "direction_index": direction_index, "source": source, "target": target,
            },
            "locked_spoken_slots": list(fields.values()) + config["logic_words"],
        },
    }
    env = make_env(row)
    before = copy.deepcopy(env.get_state())
    action = call("translator.translate", **arguments)
    checked = env.validate(action["name"], action["arguments"])
    if not checked["ok"]:
        raise ValueError(checked)
    result = env.call(action["name"], copy.deepcopy(action["arguments"]))
    if not result.get("ok") or result["translation"] != example[target]:
        raise ValueError("Runtime translation differs from the invented fixture")
    if env.get_state() != before:
        raise ValueError("Translation must not mutate any state")
    if result["from_lang"] != (source if explicit_source else None):
        raise ValueError("Runtime source-language presence changed")
    row["label"] = {"tool_calls": [action], "tool_results": [result]}
    row["state_hash_final"] = env.get_state_hash()
    return row
