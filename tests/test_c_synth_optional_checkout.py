"""Optional checkout fields must not trigger clarification or guessed values."""

import copy
import importlib
import unittest
from pathlib import Path
from unittest.mock import patch


class OptionalCheckoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        bank_dir = root / "work/c-synth/c32-banks"
        if not bank_dir.exists():
            raise unittest.SkipTest("Optional C checkout banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(bank_dir)
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_optional_checkout")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, app, explicit, seed=4200000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG, banks or self.banks, app,
            "syn-c-c99-000111" if explicit else "syn-c-c99-000110",
            seed, self.templates, explicit=explicit,
            fixture_sid="syn-c-c99-000110", wording_seed=seed + int(explicit),
        )

    def test_omission_uses_exact_defaults_and_never_asks(self):
        for app in ("grocery", "ecommerce"):
            for seed in range(4200000, 4200020):
                row = self.row(app, False, seed)
                self.assertEqual(row["label"]["tool_calls"], [
                    {"name": app + ".checkout", "arguments": {}}
                ])
                env, before, results = self.runtime.replay(row)
                after = env.get_state()
                order = results[0]["order"]
                self.assertEqual(order["items"], before[app]["cart"])
                self.assertEqual(order["total"], sum(
                    item["quantity"] * item["price"] for item in before[app]["cart"]
                ))
                self.assertNotIn("address", order)
                self.assertNotIn("delivery_time", order)
                if app == "ecommerce":
                    self.assertEqual(order["payment"], "cod")
                self.assertEqual(after[app]["cart"], [])
                self.assertEqual(after[app]["orders"][:-1], before[app]["orders"])
                self.assertTrue(self.validator.worker((row, "teammate"))["pass"])

    def test_explicit_pair_preserves_fixture_and_copies_only_provided_slots(self):
        for app in ("grocery", "ecommerce"):
            payments = set()
            for seed in range(4200000, 4200040):
                missing = self.row(app, False, seed)
                row = self.row(app, True, seed)
                self.assertEqual(missing["environment"], row["environment"])
                self.assertEqual(missing["context"], row["context"])
                self.assertEqual(missing["meta"]["contrast_group"], row["meta"]["contrast_group"])
                actions = row["label"]["tool_calls"]
                self.assertEqual(len(actions), 1)
                args = actions[0]["arguments"]
                self.assertIn(args["address"], row["audio_text"])
                self.assertEqual(set(args), {"address", "payment"} if app == "ecommerce" else {"address"})
                env, _, results = self.runtime.replay(row)
                self.assertEqual({k: results[0]["order"][k] for k in args}, args)
                self.assertEqual(env.get_state()[app]["cart"], [])
                self.assertTrue(self.validator.worker((self.runtime.render(row), "trainer"))["pass"])
                if app == "ecommerce":
                    payments.add(args["payment"])
            if app == "ecommerce":
                self.assertEqual(payments, {"cod", "ewallet", "bank"})

    def test_wording_never_changes_solver_calls_or_effect(self):
        banks = copy.deepcopy(self.banks)
        for app in ("grocery", "ecommerce"):
            for key in ("defaults", "explicit"):
                banks[app]["optional_checkout"][key] = [
                    "Ờm, " + text for text in banks[app]["optional_checkout"][key]
                ]
            for explicit in (False, True):
                before = self.row(app, explicit)
                rewritten = self.row(app, explicit, banks=banks)
                self.assertNotEqual(before["audio_text"], rewritten["audio_text"])
                for key in ("environment", "label", "state_hash_final"):
                    self.assertEqual(before[key], rewritten[key])

    def test_schema_required_field_cannot_be_silently_omitted(self):
        changed = copy.deepcopy(self.runtime.SPECS["grocery.checkout"])
        changed["parameters"]["required"] = ["address"]
        with (
            patch.dict(self.runtime.SPECS, {"grocery.checkout": changed}),
            self.assertRaisesRegex(ValueError, "must be optional"),
        ):
            self.row("grocery", False)
