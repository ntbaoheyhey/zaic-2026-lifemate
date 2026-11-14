"""Requested serving counts scale observed recipe results without filtering them."""

from __future__ import annotations

import copy
import random
from fractions import Fraction

from v19_synthetic import call


def make_row(
    catalog, banks, app, sid, seed, templates, *, scaled,
    fixture_sid=None, wording_seed=None,
):
    from c_synth_scenarios import fixture, num
    from synthlib import SPECS, make_env

    if app != "recipes" or type(scaled) is not bool:
        raise ValueError("Recipe serving mode requires recipes and a boolean")
    spec = SPECS["recipes.search"]["parameters"]
    if set(spec.get("required", [])) != {"query"}:
        raise ValueError("Query must be required and servings must remain optional")
    if spec["properties"]["servings"]["type"] != "integer":
        raise ValueError("Servings must remain an integer")
    fixture_sid = fixture_sid or sid
    state, context, _ = fixture(templates, app, fixture_sid, random.Random(seed))
    rng = random.Random(seed ^ 0xC380)
    original, unrelated = state[app]["recipes"]
    query = original["ingredients"][0]["name"]
    portions = rng.choice((1, 3, 5, 7))
    recipes = []
    for i, (base, variant) in enumerate(zip(
        (2, 4, 6), ("kiểu hấp", "kiểu nướng", "kiểu nấu"), strict=True,
    )):
        recipes.append({
            "id": f"{fixture_sid}-recipe-{i}", "name": f"Món {query} {variant}",
            "servings": base,
            "ingredients": [
                {"name": query, "quantity": rng.randrange(80, 401, 20), "unit": "g"},
                {"name": "nước lọc", "quantity": rng.randrange(100, 501, 50), "unit": "ml"},
                {"name": "muối", "quantity": "vừa đủ", "unit": ""},
            ],
            "steps": ["Sơ chế nguyên liệu.", "Nấu đến khi chín."],
        })
    recipes.append(unrelated)
    rng.shuffle(recipes)
    state[app]["recipes"] = recipes
    arguments = {"query": query}
    if scaled:
        arguments["servings"] = portions
    # Independently solve the typed request before choosing its surface form.
    expected = []
    for recipe in recipes:
        if recipe["id"] == unrelated["id"]:
            continue
        result = {k: copy.deepcopy(v) for k, v in recipe.items() if k != "steps"}
        if scaled:
            result["servings"] = portions
            for ingredient in result["ingredients"]:
                value = ingredient["quantity"]
                if isinstance(value, int) and not isinstance(value, bool):
                    amount = Fraction(value * portions, recipe["servings"])
                    ingredient["quantity"] = (
                        amount.numerator if amount.denominator == 1
                        else round(float(amount), 1)
                    )
        expected.append(result)
    words = random.Random((seed if wording_seed is None else wording_seed) ^ 0xC381)
    config = banks[app]["recipe_servings"]
    spoken = num(portions, words)
    text = words.choice(config["scaled" if scaled else "original"]).format(
        query=query, servings=spoken,
    )
    row = {
        "id": sid, "audio_text": text, "context": context, "environment": state,
        "history": [], "label": {"tool_calls": [], "tool_results": []},
        "meta": {
            "source": "C", "app": app, "family": "single", "seed": seed,
            "provenance": "U2 invented fixtures + C wording banks",
            "environment_stage": "before_history", "target_tool": "recipes.search",
            "contrast_group": "recipe-servings-" + fixture_sid,
            "recipe_servings": {
                "scaled": scaled, "servings": portions, "fixture_id": fixture_sid,
            },
            "read_uses": [{"call": 0, "purpose": "report", "explanation":
                           "Show matching recipes with their original or explicitly requested ingredient quantities."}],
            "locked_spoken_slots": [query, spoken, *config["logic_words"]],
        },
    }
    env = make_env(row)
    before = copy.deepcopy(env.get_state())
    action = call("recipes.search", **arguments)
    checked = env.validate(action["name"], action["arguments"])
    if not checked["ok"]:
        raise ValueError(checked)
    result = env.call(action["name"], copy.deepcopy(action["arguments"]))
    if not result.get("ok") or result["recipes"] != expected:
        raise ValueError("Observed recipes disagree with the independently scaled quantities")
    if env.get_state() != before:
        raise ValueError("Recipe search must not mutate the catalogue or saved list")
    row["label"] = {"tool_calls": [action], "tool_results": [result]}
    row["state_hash_final"] = env.get_state_hash()
    return row
