"""Required alert/return slots must be resolved without extra reads or guesses."""

import copy
import importlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace


class SecondaryClarificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        bank_dir = root / "work/c-synth/c30-banks"
        if not bank_dir.exists():
            raise unittest.SkipTest("Optional C secondary clarification banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(bank_dir)
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_secondary_clarification")
        cls.generator = importlib.import_module("c_generate_synth")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, app, resolved, seed=4000000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG,
            banks or self.banks,
            app,
            "syn-c-c99-000991" if resolved else "syn-c-c99-000990",
            seed,
            self.templates,
            resolved=resolved,
            fixture_sid="syn-c-c99-000990",
            wording_seed=seed + int(resolved),
        )

    def test_missing_required_slot_only_asks_without_changing_state(self):
        seen = set()
        for app in ("stocks", "ecommerce"):
            for seed in range(4000000, 4000040):
                row = self.row(app, False, seed)
                slot = row["meta"]["secondary_clarification"]["slot"]
                seen.add((app, slot))
                self.assertEqual(
                    row["label"]["tool_calls"],
                    [
                        {
                            "name": "sys.ask_missing_info",
                            "arguments": {
                                "tool_name": self.banks[app]["secondary_clarification"][
                                    "tool"
                                ],
                                "params": [slot],
                            },
                        }
                    ],
                )
                env, before, _ = self.runtime.replay(row)
                self.assertEqual(before, env.get_state())
                self.assertTrue(self.validator.worker((row, "teammate"))["pass"])
        self.assertEqual(
            seen,
            {("stocks", "price"), ("stocks", "direction"), ("ecommerce", "reason")},
        )

    def test_resolution_uses_same_request_and_observed_identity_once(self):
        for app in ("stocks", "ecommerce"):
            for seed in range(4000000, 4000040):
                missing = self.row(app, False, seed)
                row = self.row(app, True, seed)
                metadata = row["meta"]["secondary_clarification"]
                self.assertEqual(row["environment"], missing["environment"])
                self.assertEqual(row["history"][:-2], missing["history"])
                self.assertEqual(
                    row["history"][-2]["audio_text"], missing["audio_text"]
                )
                self.assertEqual(
                    row["history"][-1]["tool_calls"], missing["label"]["tool_calls"]
                )
                self.assertEqual(len(row["label"]["tool_calls"]), 1)
                action = row["label"]["tool_calls"][0]
                self.assertEqual(
                    action["arguments"][metadata["slot"]], metadata["value"]
                )
                if app == "ecommerce":
                    observed = row["history"][1]["tool_results"][0]["orders"]
                    matching = [
                        o
                        for o in observed
                        if o["id"] == action["arguments"]["order_id"]
                    ]
                    self.assertEqual(len(matching), 1)
                    self.assertEqual(matching[0]["status"], "delivered")
                    self.assertIn(
                        matching[0]["items"][0]["name"], missing["audio_text"]
                    )
                env, before, _ = self.runtime.replay(row)
                self.assertNotEqual(before, env.get_state())
                self.assertTrue(self.validator.worker((row, "teammate"))["pass"])
                self.assertTrue(
                    self.validator.worker((self.runtime.render(row), "trainer"))["pass"]
                )

    def test_wording_does_not_choose_calls_or_effects(self):
        banks = copy.deepcopy(self.banks)
        for app in ("stocks", "ecommerce"):
            for slot in banks[app]["secondary_clarification"]["slots"].values():
                for key in ("requests", "answers"):
                    slot[key] = ["Ờm, " + text for text in slot[key]]
            for resolved in (False, True):
                original = self.row(app, resolved)
                rewritten = self.row(app, resolved, banks=banks)
                self.assertNotEqual(original["audio_text"], rewritten["audio_text"])
                for key in ("environment", "label", "state_hash_final"):
                    self.assertEqual(original[key], rewritten[key])

    def test_only_required_slots_can_trigger_clarification(self):
        banks = copy.deepcopy(self.banks)
        config = banks["stocks"]["secondary_clarification"]
        config["slots"] = {"invented_optional": next(iter(config["slots"].values()))}
        with self.assertRaisesRegex(ValueError, "Only a required slot"):
            self.row("stocks", False, banks=banks)

    def test_missing_symbol_is_not_inferred_from_the_available_portfolio(self):
        root = Path(__file__).resolve().parents[1]
        path = root / "work/c-synth/c31-banks/stocks.yaml"
        if not path.exists():
            self.skipTest("Optional C symbol clarification bank absent")
        banks = copy.deepcopy(self.banks)
        banks["stocks"] = json.loads(path.read_text())
        config = banks["stocks"]["secondary_clarification"]
        config["slots"] = {"symbol": config["slots"]["symbol"]}
        for seed in range(4100000, 4100020):
            missing = self.row("stocks", False, seed, banks)
            resolved = self.row("stocks", True, seed, banks)
            symbol = resolved["label"]["tool_calls"][0]["arguments"]["symbol"]
            self.assertNotIn(symbol, missing["audio_text"])
            self.assertIn(symbol, resolved["audio_text"])
            self.assertEqual(
                missing["label"]["tool_calls"],
                [{"name": "sys.ask_missing_info", "arguments": {
                    "tool_name": "stocks.set_price_alert", "params": ["symbol"]
                }}],
            )
            self.assertEqual(resolved["history"][-2]["audio_text"], missing["audio_text"])
            self.assertEqual(resolved["environment"], missing["environment"])
            self.assertEqual(len(resolved["label"]["tool_calls"]), 1)
            for row in (missing, resolved):
                outcome = self.validator.worker((row, "teammate"))
                self.assertTrue(outcome["pass"], outcome)
            env, before, _ = self.runtime.replay(missing)
            self.assertEqual(before, env.get_state())
            env, before, _ = self.runtime.replay(resolved)
            self.assertNotEqual(before, env.get_state())

    def test_focus_cannot_silently_route_to_the_primary_solver(self):
        with tempfile.TemporaryDirectory() as folder:
            args = SimpleNamespace(
                batch="c99", seed=4100000, jobs=2,
                secondary_focus=True, secondary_clarification=False,
                output=Path(folder) / "never-created",
            )
            with self.assertRaisesRegex(ValueError, "requires the secondary"):
                self.generator.generate(args)
            self.assertFalse(args.output.exists())

    def test_resume_preserves_pending_secondary_pair(self):
        row = self.row("stocks", False)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "checkpoint.jsonl"
            path.write_text(json.dumps(row) + "\n")
            _, _, pending = self.generator.restore_checkpoint(
                path,
                SimpleNamespace(batch="c99", seed=4000000, offset=0),
                ["ask", "history_correction"],
            )
        self.assertEqual(
            pending,
            [
                {
                    "app": "stocks",
                    "seed": 4000000,
                    "group": row["meta"]["contrast_group"],
                    "kind": "secondary_clarification",
                    "fixture_id": row["id"],
                }
            ],
        )

    def test_resume_does_not_pair_an_already_resolved_dialogue(self):
        row = self.row("ecommerce", True)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "checkpoint.jsonl"
            path.write_text(json.dumps(row) + "\n")
            _, _, pending = self.generator.restore_checkpoint(
                path,
                SimpleNamespace(batch="c99", seed=4000000, offset=0),
                ["history_correction", "lookup_act"],
            )
        self.assertEqual(pending, [])


if __name__ == "__main__":
    unittest.main()
