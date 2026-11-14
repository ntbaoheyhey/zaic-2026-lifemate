"""Independent correctness checks for the CPU U2 spoken extension."""

import copy
import importlib
import random
import unittest
from pathlib import Path


class SpokenTasksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        if not (cls.root / "outputs/handoff/v22/synth/pack-v1/synthlib.py").exists():
            raise unittest.SkipTest("Optional C pack absent")
        cls.s = importlib.import_module("c_synth_scenarios")
        cls.g = importlib.import_module("c_generate_synth")
        cls.v = importlib.import_module("validate_synth")
        cls.i = importlib.import_module("c_synth_intake")
        cls.banks = cls.s.banks_at(cls.root / "work/c-synth/banks")
        cls.catalog = importlib.import_module("synthlib").CATALOG
        cls.templates = cls.s.blueprints(cls.catalog)

    def row(self, app, family, seed=1045600):
        return self.s.make_row(
            self.catalog,
            self.banks,
            app,
            family,
            "syn-c-c99-000001",
            seed,
            self.templates,
            paired=True,
        )

    def test_all_tools_and_behaviours_replay(self):
        tools = set()
        for i in range(1200):
            app = self.s.APPS[i % 11]
            family = list(self.s.FAMILIES)[(i // 11) % 9]
            if family == "date_time":
                app = self.s.DATE_APPS[i % 4]
            row = self.row(app, family, 1040000 + i)
            outcome = self.v.worker((row, "teammate"))
            self.assertTrue(outcome["pass"], (app, family, outcome))
            tools.update(c["name"] for c in row["label"]["tool_calls"])
        expected = {t for b in self.banks.values() for t in b["tools"]}
        self.assertTrue(expected <= tools, expected - tools)

    def test_multi_item_ids_are_reused_from_broad_search_results(self):
        reused = 0
        for seed in range(1040000, 1040100):
            row = self.row("ecommerce", "multi_item", seed)
            calls = row["label"]["tool_calls"]
            if row["meta"].get("reused_observed_record_reads"):
                reused += 1
                self.assertEqual(
                    [c["name"] for c in calls],
                    [
                        "ecommerce.search",
                        "ecommerce.add_to_cart",
                        "ecommerce.add_to_cart",
                    ],
                )
                observed = row["label"]["tool_results"][0]["products"]
                self.assertTrue(
                    {c["arguments"]["product_id"] for c in calls[1:]}
                    <= {record["id"] for record in observed}
                )
                outcome = self.v.worker((row, "teammate"))
                self.assertTrue(outcome["pass"], outcome)
        self.assertGreater(reused, 0)

    def test_known_history_missing_slot_and_unknown_id_contrasts(self):
        for app in (
            "grocery",
            "pantry",
            "event_tickets",
            "parking",
            "train_bus_tickets",
        ):
            known = self.row(app, "history_correction")
            unknown = self.row(app, "lookup_act")
            missing = self.row(app, "ask")
            self.assertEqual(
                known["label"]["tool_calls"], unknown["label"]["tool_calls"][-1:]
            )
            self.assertEqual(
                missing["label"]["tool_calls"][0]["name"], "sys.ask_missing_info"
            )
            self.assertTrue(known["history"][1]["tool_results"])
            self.assertGreater(
                len(unknown["label"]["tool_calls"]), len(known["label"]["tool_calls"])
            )

    def test_conditions_include_failure_without_write(self):
        for app in (
            "grocery",
            "recipes",
            "parking",
            "pantry",
            "train_bus_tickets",
            "event_tickets",
        ):
            decisions = set()
            for seed in range(1050000, 1050020):
                row = self.row(app, "conditions", seed)
                decision = row["meta"]["condition_decision"]
                decisions.add(decision)
                self.assertEqual(len(row["label"]["tool_calls"]), 2 if decision else 1)
            self.assertEqual(decisions, {False, True})

    def test_wording_mutations_do_not_change_solver(self):
        row = self.row("parking", "date_time")
        banks = copy.deepcopy(self.banks)
        banks["parking"]["tools"]["parking.reserve"] = [
            "Different wording {q} {place} {when}"
        ] * 20
        changed = self.s.make_row(
            self.catalog,
            banks,
            "parking",
            "date_time",
            row["id"],
            1045600,
            self.templates,
            paired=True,
        )
        self.assertNotEqual(row["audio_text"], changed["audio_text"])
        self.assertEqual(row["label"], changed["label"])
        self.assertEqual(row["state_hash_final"], changed["state_hash_final"])

    def test_distractor_context_preserves_all_family_solvers(self):
        history_added = 0
        for i in range(198):
            app = self.s.APPS[i % 11]
            family = list(self.s.FAMILIES)[(i // 11) % 9]
            if family == "date_time":
                app = self.s.DATE_APPS[i % 4]
            row = self.row(app, family, 1800000 + i)
            original = copy.deepcopy(row)
            self.s.enrich_context(row, self.catalog, self.banks, 1800000 + i)
            installed = row["context"]["installed_apps"]
            self.assertGreaterEqual(len(installed), 8)
            self.assertLessEqual(len(installed), 14)
            self.assertTrue(
                set(original["context"]["installed_apps"]) <= set(installed)
            )
            self.assertEqual(row["label"], original["label"])
            self.assertEqual(row["audio_text"], original["audio_text"])
            self.assertEqual(
                {k: v for k, v in row["environment"].items() if k != "_meta"},
                {k: v for k, v in original["environment"].items() if k != "_meta"},
            )
            if original["history"]:
                self.assertEqual(row["history"], original["history"])
            elif row["history"]:
                history_added += 1
                self.assertFalse(any(t.get("tool_calls") for t in row["history"]))
            self.assertTrue(self.v.worker((row, "teammate"))["pass"], (app, family))
        self.assertGreater(history_added, 15)

    def test_strict_price_ceiling_excludes_equality_and_above(self):
        banks = copy.deepcopy(self.banks)
        for bank in banks.values():
            bank.pop("selection_phrases", None)
        for app in self.s.PRICE_PATHS:
            outcomes = set()
            for seed in range(1700000, 1700080):
                row = self.s.make_row(
                    self.catalog,
                    banks,
                    app,
                    "conditions",
                    "price-fixture",
                    seed,
                    self.templates,
                )
                if row["meta"].get("condition_kind") != "strict_unit_price_ceiling":
                    continue
                use = row["meta"]["read_uses"][0]
                value = row["label"]["tool_results"][0]
                for part in use["path"]:
                    value = value[part]
                difference = value - use["value"]
                outcomes.add((difference > 0) - (difference < 0))
                should_act = difference < 0
                self.assertEqual(
                    len(row["label"]["tool_calls"]), 2 if should_act else 1
                )
                self.assertEqual(row["meta"]["condition_decision"], should_act)
                self.assertEqual(use["decision"], not should_act)
                self.assertFalse(use["action_when"])
                self.assertTrue(self.v.worker((row, "teammate"))["pass"])
            self.assertEqual(outcomes, {-1, 0, 1}, app)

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

    def test_deictic_action_uses_the_unambiguous_historical_record(self):
        paths = {
            "grocery": (["products", 0, "id"], "product_id"),
            "ecommerce": (["products", 0, "id"], "product_id"),
            "recipes": (["recipes", 0, "id"], "recipe_id"),
            "parking": (["lots", 0, "id"], "lot_id"),
            "pantry": (["items", 0, "id"], "item_id"),
            "train_bus_tickets": (["trips", 0, "id"], "trip_id"),
            "event_tickets": (["events", 0, "id"], "event_id"),
            "stocks": (["quote", "symbol"], "symbol"),
            "habit_tracker": (["habits", 0, "id"], "habit_id"),
        }
        for app, (path, argument) in paths.items():
            count = 0
            for seed in range(1900000, 1900020):
                row = self.row(app, "history_correction", seed)
                if not row["meta"].get("history_reference"):
                    continue
                count += 1
                record = row["history"][1]["tool_results"][0]
                for key in path:
                    record = record[key]
                self.assertEqual(len(row["label"]["tool_calls"]), 1)
                action = row["label"]["tool_calls"][0]
                self.assertEqual(action["arguments"][argument], record)
                self.assertNotIn(record, row["audio_text"])
                if app in ("pantry", "habit_tracker"):
                    self.assertIn("đầu", row["audio_text"])
                self.assertTrue(self.v.worker((row, "teammate"))["pass"])
            self.assertGreater(count, 0, app)

    def test_noise_preserves_price_comparison(self):
        for before, after in (("thấp", "cao"), ("bằng", ""), ("giá", "giờ")):
            row = self.row("parking", "conditions")
            row["audio_text"] = "Chỉ đặt nếu giá thấp hơn mức đó, bằng thì thôi."
            conf = {"patterns": [{"from": before, "to": after, "weight": 100}]}
            self.assertFalse(self.g.safe_noise(row, conf, 1000000))
            self.assertNotIn("audio_text_asr", row)

    def test_coverage_override_replays_every_tool(self):
        for app, bank in self.banks.items():
            for tool in bank["tools"]:
                row = self.s.make_row(
                    self.catalog,
                    self.banks,
                    app,
                    "single",
                    "syn-c-c99-000001",
                    1420000,
                    self.templates,
                    target_tool=tool,
                )
                self.assertEqual(row["label"]["tool_calls"][-1]["name"], tool)
                self.assertTrue(self.v.worker((row, "teammate"))["pass"])

    def test_recipe_missing_slot_bank_preserves_ask_and_state(self):
        banks = copy.deepcopy(self.banks)
        banks["recipes"]["missing_slots"] = {
            "recipe_id": ["Lưu công thức giùm mình, tên món thì mình chưa quyết."] * 20
        }
        for seed in range(1410000, 1410020):
            row = self.s.make_row(
                self.catalog,
                banks,
                "recipes",
                "ask",
                "syn-c-c99-000002",
                seed,
                self.templates,
            )
            self.assertIn("tên món thì mình chưa quyết", row["audio_text"])
            self.assertEqual(
                row["label"]["tool_calls"],
                [
                    {
                        "name": "sys.ask_missing_info",
                        "arguments": {
                            "tool_name": "recipes.save",
                            "params": ["recipe_id"],
                        },
                    }
                ],
            )
            for recipe in row["environment"]["recipes"]["recipes"]:
                self.assertNotIn(recipe["name"], row["audio_text"])
            self.assertTrue(self.v.worker((row, "teammate"))["pass"])

    def test_bit_distance_matches_dynamic_programming(self):
        rng = random.Random(4)
        for _ in range(250):
            a = "".join(rng.choices("abcđỡ", k=rng.randrange(25)))
            b = "".join(rng.choices("abcđỡ", k=rng.randrange(25)))
            self.assertEqual(
                self.g.bit_distance(a, b), self.g.apply_confusions.distance(a, b)
            )

    def test_noise_cannot_introduce_temporal_or_negation_slots(self):
        row = self.row("parking", "date_time")
        conf = {
            "patterns": [
                {"from": "giờ", "to": "tháng", "weight": 100},
                {"from": "", "to": "không", "left_context": "đặt", "weight": 100},
            ]
        }
        self.assertFalse(self.g.safe_noise(row, conf, 1000000))
        self.assertNotIn("audio_text_asr", row)

    def test_scenario_dedupe_ignores_id_renaming(self):
        row = self.row("grocery", "lookup_act")
        other = copy.deepcopy(row)
        text = self.i.canonical(other).replace("syn-c-c99-000001", "syn-s1-111111")
        other = __import__("json").loads(text)
        self.assertEqual(self.i.scenario_key(row), self.i.scenario_key(other))
        kept, rejected = self.i.filter_candidates(
            [other], [row], (set(), set(), set(), set()), set()
        )
        self.assertFalse(kept)
        self.assertTrue(rejected)

    def test_noise_does_not_insert_inside_literal_content(self):
        row = self.row("translator", "single")
        conf = {
            "patterns": [{"from": "", "to": "ạ", "left_context": "theo", "weight": 100}]
        }
        self.assertFalse(self.g.safe_noise(row, conf, 1000001))
        self.assertNotIn("audio_text_asr", row)

    def test_noise_preserves_indefinite_and_missing_quantities(self):
        for word in ("số", "lượng", "bao", "nhiêu", "vài", "mấy"):
            for source, target in ((word, ""), ("", word), (word, "nha")):
                with self.subTest(source=source, target=target):
                    row = self.row("ecommerce", "ask")
                    row["audio_text"] = (
                        "Mình lấy một số cái bút, chưa chốt số lượng; "
                        "bao nhiêu hay vài cái, mấy cái thì chưa quyết nha."
                    )
                    conf = {"patterns": [{
                        "from": source, "to": target, "weight": 10,
                        "left_context": "nha" if not source else "",
                    }]}
                    self.assertFalse(self.g.safe_noise(row, conf, 1000000))
                    self.assertNotIn("audio_text_asr", row)

    def test_noise_cannot_introduce_group_quantity(self):
        row = self.row("parking", "lookup_act")
        row["audio_text"] = "Đăng ký gửi xe bãi An Bình vào 10 giờ ngày mai, một giờ."
        conf = {
            "patterns": [
                {"from": "", "to": "nhóm", "left_context": "gửi", "weight": 100}
            ]
        }
        self.assertFalse(self.g.safe_noise(row, conf, 1000000))
        self.assertNotIn("audio_text_asr", row)

    def test_noise_preserves_action_direction_and_condition_outcome(self):
        cases = [
            ("Cho đặt chỗ vào ngày mai", "vào", "khỏi"),
            ("Cho đặt một chỗ nhé", "cho", "chả"),
            ("Bỏ đơn hàng đang giao", "bỏ", "bật"),
            ("Nếu bãi trống thì đặt nhé", "trống", "đóng"),
            ("Không đúng thì thôi", "thôi", "đi"),
            ("Nếu giá từ đó trở lên thì mua", "lên", ""),
        ]
        for text, before, after in cases:
            with self.subTest(text=text):
                row = self.row("parking", "lookup_act")
                row["audio_text"] = text
                conf = {"patterns": [{"from": before, "to": after, "weight": 100}]}
                self.assertFalse(self.g.safe_noise(row, conf, 1000000))
                self.assertNotIn("audio_text_asr", row)

    def test_missing_slot_variants_name_the_blocked_tool_and_replay_without_effect(
        self,
    ):
        variants = {
            "parking": (
                "parking.reserve",
                "from_time",
                "Đặt bãi {place} trong {q} giờ, chưa biết lúc bắt đầu.",
            ),
            "train_bus_tickets": (
                "train_bus_tickets.search",
                "date",
                "Mình muốn đi từ {origin} tới {destination}, chưa chọn ngày đi.",
            ),
            "translator": (
                "translator.translate",
                "text",
                "Dịch sang tiếng Anh, mình chưa gửi đoạn cần dịch.",
            ),
            "grocery": (
                "grocery.add_to_cart",
                "product_id",
                "Cho {q} hộp vào giỏ đi chợ, mình chưa chọn món.",
            ),
        }
        for app, (tool, slot, text) in variants.items():
            banks = copy.deepcopy(self.banks)
            banks[app]["ask_variants"] = [
                {"tool": tool, "slot": slot, "phrases": [text] * 20}
            ]
            found = []
            for seed in range(1600000, 1600020):
                row = self.s.make_row(
                    self.catalog,
                    banks,
                    app,
                    "ask",
                    "syn-c-c99-000003",
                    seed,
                    self.templates,
                )
                if row["meta"].get("ask_variant"):
                    found.append(row)
                    self.assertEqual(
                        row["label"]["tool_calls"],
                        [
                            {
                                "name": "sys.ask_missing_info",
                                "arguments": {"tool_name": tool, "params": [slot]},
                            }
                        ],
                    )
                    self.assertTrue(self.v.worker((row, "teammate"))["pass"])
                    if slot == "from_time":
                        self.assertNotIn("ngày", row["audio_text"])
                    if slot == "date":
                        self.assertNotRegex(row["audio_text"], r"\d{1,2}/\d{1,2}")
            self.assertTrue(found, app)


if __name__ == "__main__":
    unittest.main()
