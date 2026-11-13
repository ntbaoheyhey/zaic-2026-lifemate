"""Clarification never selects an arbitrary match or changes inventory."""

import copy
import importlib
import unittest
from pathlib import Path


class SearchDisambiguationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        banks = root / "work/c-synth/c18-banks"
        if not banks.exists():
            raise unittest.SkipTest("Optional C choice wording banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(banks)
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_disambiguation")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, app, seed=2800000, specified=False, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            app,
            "syn-c-c99-000818",
            seed,
            self.templates,
            specified=specified,
        )

    def test_multiple_matches_ask_only_identity_and_do_not_mutate(self):
        for app, (collection, target, key, _) in self.module.TARGETS.items():
            for seed in range(2800000, 2800010):
                row = self.row(app, seed)
                env, before, results = self.runtime.replay(row)
                self.assertEqual(len(results[0][collection]), 2)
                self.assertEqual(
                    row["label"]["tool_calls"][-1],
                    {
                        "name": "sys.ask_missing_info",
                        "arguments": {"tool_name": target, "params": [key]},
                    },
                )
                self.assertEqual(before, env.get_state())
                self.assertTrue(self.validator.worker((row, "teammate"))["pass"])

    def test_specific_variant_uses_observed_id_and_requested_quantity(self):
        for app, (collection, target, key, _) in self.module.TARGETS.items():
            for seed in range(2800000, 2800010):
                row = self.row(app, seed, specified=True)
                env, before, results = self.runtime.replay(row)
                self.assertEqual(len(results[0][collection]), 1)
                action = row["label"]["tool_calls"][-1]
                self.assertEqual(action["name"], target)
                self.assertEqual(
                    action["arguments"][key], results[0][collection][0]["id"]
                )
                self.assertNotEqual(before, env.get_state())
                rendered = self.runtime.render(row)
                self.assertTrue(self.validator.worker((rendered, "trainer"))["pass"])
                ambiguous = self.row(app, seed)
                self.assertEqual(ambiguous["environment"], row["environment"])

    def test_result_order_and_price_cannot_resolve_an_ambiguous_identity(self):
        for app, (collection, target, key, _) in self.module.TARGETS.items():
            options = [{"id": "left", "price": 1}, {"id": "right", "price": 99}]
            forward = self.module.solve(app, {collection: options}, 4)
            reverse = self.module.solve(app, {collection: options[::-1]}, 4)
            self.assertEqual(forward, reverse)
            self.assertEqual(forward["name"], "sys.ask_missing_info")
            self.assertEqual(
                self.module.solve(app, {collection: options[1:]}, 4),
                {
                    "name": target,
                    "arguments": {key: "right", "quantity": 4},
                },
            )

    def test_wording_does_not_drive_the_solver(self):
        altered = copy.deepcopy(self.banks)
        for app in self.module.TARGETS:
            altered[app]["candidate_choice"]["phrases"] = [
                "À, " + p for p in altered[app]["candidate_choice"]["phrases"]
            ]
            first, second = self.row(app), self.row(app, banks=altered)
            self.assertNotEqual(first["audio_text"], second["audio_text"])
            for key in ("label", "environment", "state_hash_final"):
                self.assertEqual(first[key], second[key])

    def test_distinct_row_ids_and_wording_retries_retain_one_contrast_fixture(self):
        for app in self.module.TARGETS:
            ambiguous = self.row(app)
            specified = self.module.make_row(
                self.runtime.CATALOG,
                self.banks,
                app,
                "syn-c-c99-000819",
                2800000,
                self.templates,
                specified=True,
                fixture_sid=ambiguous["id"],
                wording_seed=2800008,
            )
            self.assertNotEqual(ambiguous["id"], specified["id"])
            self.assertEqual(ambiguous["environment"], specified["environment"])
            self.assertEqual(ambiguous["context"], specified["context"])
            action = specified["label"]["tool_calls"][-1]
            self.assertNotEqual(action["name"], "sys.ask_missing_info")
            self.assertTrue(self.validator.worker((specified, "teammate"))["pass"])


if __name__ == "__main__":
    unittest.main()
