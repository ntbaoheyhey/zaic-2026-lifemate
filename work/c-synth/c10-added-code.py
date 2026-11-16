"""Typed cheapest-eligible goals over actual U2 tool observations."""

from __future__ import annotations

import copy

from v19_synthetic import call

CHOICE_APPS = {
    "grocery": ("products", "name", "price", "in_stock", "product_id"),
    "ecommerce": ("products", "name", "price", "in_stock", "product_id"),
    "parking": ("lots", "name", "price_per_hour", "available_spots", "lot_id"),
    "train_bus_tickets": ("trips", "operator", "price", "seats_left", "trip_id"),
    "event_tickets": ("events", "name", "price", "available", "event_id"),
}


def select_observed(app, result, excluded, quantity):
    """Choose from runtime results, independent of wording or fixture order."""
    collection, name_key, price_key, capacity_key, _ = CHOICE_APPS[app]
    minimum = 1 if app == "parking" else quantity
    eligible = [
        record
        for record in result[collection]
        if record[name_key] != excluded
        and (
            record[capacity_key] is True
            if capacity_key == "in_stock"
            else record[capacity_key] >= minimum
        )
    ]
    return min(eligible, key=lambda r: r[price_key]) if eligible else None


def choice_row(state, context, values, bank, app, sid, seed, rng):
    from c_synth_scenarios import ACTION, goal, spoken_fields
    from synthlib import make_env

    collection, name_key, price_key, capacity_key, id_argument = CHOICE_APPS[app]
    base = copy.deepcopy(state[app][collection][0])
    tags = rng.sample(bank["selection_names"], 3)
    prices = rng.sample(range(8, 80), 3)
    query = rng.choice(bank["selection_queries"])
    records = []
    for index, (tag, price) in enumerate(zip(tags, prices, strict=True)):
        record = copy.deepcopy(base)
        if index:
            record["id"] += f"-option-{index}"
        record[name_key] = tag if app == "train_bus_tickets" else query + " " + tag
        if app == "parking":
            record[name_key] = bank["selection_prefix"] + values["place"] + " " + tag
        record[price_key] = price * 1000
        record[capacity_key] = (
            True if capacity_key == "in_stock" else values["q"] + index + 2
        )
        if app == "train_bus_tickets":
            record["depart"] = f"{9 + index * 2:02d}:00"
            record["arrive"] = f"{11 + index * 2:02d}:00"
        records.append(record)
    excluded_index = rng.randrange(3)
    excluded = records[excluded_index][name_key]
    other_indices = [i for i in range(3) if i != excluded_index]
    no_eligible = rng.random() < 0.25
    unavailable_indices = other_indices if no_eligible else [rng.choice(other_indices)]
    # Some rows retain both eligible options, making the price ranking decisive.
    if not no_eligible and rng.random() < 0.5:
        unavailable_indices = []
    for index in unavailable_indices:
        records[index][capacity_key] = False if capacity_key == "in_stock" else 0
    rng.shuffle(records)
    state[app][collection] = records
    target = app + "." + ACTION[app]
    typed_goal = goal(app, target, state, values)
    fields = spoken_fields(values, typed_goal, rng)
    fields.update(query=query, excluded=excluded)
    lookup = copy.deepcopy(typed_goal["reads"][0])
    if app in ("grocery", "ecommerce", "event_tickets"):
        lookup["arguments"] = {"query": query}
    row = {
        "id": sid,
        "audio_text": rng.choice(bank["selection_phrases"]).format(**fields),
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
            "condition_kind": "cheapest_eligible_named_exclusion",
            "selection_excluded": excluded,
            "selection_quantity": values["q"],
            "target_tool": target,
            "read_uses": [
                {
                    "call": 0,
                    "purpose": "report",
                    "explanation": "Explicit search; select the lowest-priced available result after the named exclusion, otherwise stop.",
                }
            ],
            "locked_spoken_slots": [
                str(fields[key]) for key in ("q", "day", "when", "query", "excluded")
            ]
            + bank["selection_logic_words"],
        },
    }
    env = make_env(row)
    observed = copy.deepcopy(env.call(lookup["name"], lookup["arguments"]))
    if not observed.get("ok"):
        raise ValueError(observed)
    chosen = select_observed(app, observed, excluded, values["q"])
    calls, results = [lookup], [observed]
    if chosen:
        arguments = {**typed_goal["args"], id_argument: chosen["id"]}
        action = call(target, **arguments)
        checked = env.validate(target, arguments)
        result = copy.deepcopy(env.call(target, arguments))
        if not checked["ok"] or not result.get("ok") or result.get("done") is False:
            raise ValueError((checked, result))
        calls.append(action)
        results.append(result)
    row["meta"]["condition_decision"] = chosen is not None
    row["label"].update(tool_calls=calls, tool_results=results)
    row["state_hash_final"] = env.get_state_hash()
    return row

        if bank.get("selection_phrases") and len(set(bank["selection_phrases"])) < 20:
            raise ValueError("Every selection bank needs 20 phrasings")
    if family == "conditions" and bank.get("selection_phrases") and rng.random() < 0.6:
        from c_synth_selection import choice_row

        return choice_row(state, ctx, v, bank, app, sid, seed, rng)
        banks = copy.deepcopy(self.banks)
        for bank in banks.values():
            bank.pop("selection_phrases", None)
                row = self.s.make_row(
                    self.catalog,
                    banks,
                    app,
                    "conditions",
                    "price-fixture",
                    seed,
                    self.templates,
                )
    def test_selection_excludes_cheapest_and_ignores_unavailable_options(self):
        from c_synth_selection import select_observed

        options = [
            {"id": "low", "name": "excluded", "price": 1000, "in_stock": True},
            {"id": "middle", "name": "available", "price": 2000, "in_stock": True},
            {"id": "high", "name": "expensive", "price": 3000, "in_stock": True},
        ]
        for app in ("grocery", "ecommerce"):
            for records in (options, options[::-1], options[1:] + options[:1]):
                result = {"products": records}
                self.assertEqual(
                    select_observed(app, result, "excluded", 5)["id"], "middle"
                )
            changed = copy.deepcopy(options)
            changed[1]["in_stock"] = False
            self.assertEqual(
                select_observed(app, {"products": changed}, "excluded", 5)["id"], "high"
            )
            changed[2]["in_stock"] = False
            self.assertIsNone(
                select_observed(app, {"products": changed}, "excluded", 5)
            )

    def test_selection_capacity_is_quantity_for_tickets_and_one_for_parking(self):
        from c_synth_selection import select_observed

        cases = {
            "parking": ("lots", "name", "price_per_hour", "available_spots", 1),
            "train_bus_tickets": ("trips", "operator", "price", "seats_left", 4),
            "event_tickets": ("events", "name", "price", "available", 4),
        }
        for app, (key, name, price, capacity, minimum) in cases.items():
            rows = [
                {"id": "x", name: "excluded", price: 1000, capacity: 10},
                {"id": "y", name: "allowed", price: 2000, capacity: minimum},
                {"id": "z", name: "reserve", price: 3000, capacity: 10},
            ]
            self.assertEqual(
                select_observed(app, {key: rows}, "excluded", 4)["id"], "y"
            )
            rows[1][capacity] -= 1
            self.assertEqual(
                select_observed(app, {key: rows}, "excluded", 4)["id"], "z"
            )
            rows[2][capacity] = 0
            self.assertIsNone(select_observed(app, {key: rows}, "excluded", 4))

    def test_selection_rows_replay_both_decisions_and_resist_wording_changes(self):
        choices = {
            "grocery": "products",
            "ecommerce": "products",
            "parking": "lots",
            "train_bus_tickets": "trips",
            "event_tickets": "events",
        }
        banks = copy.deepcopy(self.banks)
        for app in choices:
            banks[app]["selection_phrases"] = [
                "Ờ, " + p for p in banks[app]["selection_phrases"]
            ]
            outcomes, positions = set(), set()
            for seed in range(2000000, 2000060):
                row = self.row(app, "conditions", seed)
                if (
                    row["meta"].get("condition_kind")
                    != "cheapest_eligible_named_exclusion"
                ):
                    continue
                calls = row["label"]["tool_calls"]
                outcomes.add(len(calls))
                records = row["label"]["tool_results"][0][choices[app]]
                self.assertEqual(len(records), 3)
                self.assertIn(row["meta"]["selection_excluded"], row["audio_text"])
                if len(calls) == 2:
                    selected_id = next(
                        v
                        for k, v in calls[-1]["arguments"].items()
                        if k.endswith("_id")
                    )
                    positions.add(
                        next(i for i, r in enumerate(records) if r["id"] == selected_id)
                    )
                self.assertTrue(self.v.worker((row, "teammate"))["pass"])
                changed = self.s.make_row(
                    self.catalog,
                    banks,
                    app,
                    "conditions",
                    row["id"],
                    seed,
                    self.templates,
                    paired=True,
                )
                self.assertNotEqual(row["audio_text"], changed["audio_text"])
                self.assertEqual(row["label"], changed["label"])
                self.assertEqual(row["state_hash_final"], changed["state_hash_final"])
            self.assertEqual(outcomes, {1, 2}, app)
            self.assertEqual(positions, {0, 1, 2}, app)

