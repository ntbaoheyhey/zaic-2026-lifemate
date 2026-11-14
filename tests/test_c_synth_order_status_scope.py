"""Requested scope must survive optional IDs, missing records and wording noise."""

import copy
import importlib
import unittest
from pathlib import Path
from unittest.mock import patch


class OrderStatusScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bank_dir = Path(__file__).resolve().parents[1] / "work/c-synth/c37-banks"
        if not bank_dir.exists():
            raise unittest.SkipTest("C order-status banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(bank_dir)
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_order_status_scope")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, selected, found, seed=4700000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG, banks or self.banks, "ecommerce",
            "syn-c-c99-000601" if selected else "syn-c-c99-000600", seed,
            self.templates, selected_only=selected, found=found,
            fixture_sid="syn-c-c99-000600", wording_seed=seed + int(selected),
        )

    def test_scope_and_existence_matrix_replays_without_changes(self):
        for seed in range(4700000, 4700020):
            for found in (False, True):
                full, selected = self.row(False, found, seed), self.row(True, found, seed)
                self.assertEqual(full["environment"], selected["environment"])
                self.assertEqual(full["state_hash_final"], selected["state_hash_final"])
                self.assertEqual(full["meta"]["contrast_group"], selected["meta"]["contrast_group"])
                for row, count in ((full, 3), (selected, int(found))):
                    self.assertEqual(len(row["label"]["tool_calls"]), 1)
                    self.assertEqual(len(row["label"]["tool_results"][0]["orders"]), count)
                    env, before, _ = self.runtime.replay(row)
                    self.assertEqual(env.get_state(), before)
                    self.assertTrue(self.validator.worker((self.runtime.render(row), "trainer"))["pass"])
                args = selected["label"]["tool_calls"][0]["arguments"]
                self.assertEqual(full["label"]["tool_calls"][0]["arguments"], {})
                self.assertEqual(set(args), {"order_id"})
                self.assertIn(args["order_id"], selected["audio_text"])
                self.assertTrue(all(o["id"] == args["order_id"] for o in selected["label"]["tool_results"][0]["orders"]))

    def test_unknown_order_is_read_without_asking_or_writing(self):
        row = self.row(True, False)
        self.assertEqual(row["label"]["tool_calls"][0]["name"], "ecommerce.order_status")
        self.assertEqual(row["label"]["tool_results"][0]["orders"], [])

    def test_wording_does_not_select_scope_or_records(self):
        banks = copy.deepcopy(self.banks)
        for mode in ("all", "selected"):
            banks["ecommerce"]["order_status_scope"][mode] = [
                "Nha bạn, " + text for text in banks["ecommerce"]["order_status_scope"][mode]
            ]
        for selected in (False, True):
            a, b = self.row(selected, True), self.row(selected, True, banks=banks)
            self.assertNotEqual(a["audio_text"], b["audio_text"])
            for key in ("label", "environment", "state_hash_final"):
                self.assertEqual(a[key], b[key])

    def test_changed_catalog_cannot_make_the_omitted_id_required(self):
        changed = copy.deepcopy(self.runtime.SPECS["ecommerce.order_status"])
        changed["parameters"]["required"] = ["order_id"]
        with (
            patch.dict(self.runtime.SPECS, {"ecommerce.order_status": changed}),
            self.assertRaisesRegex(ValueError, "optional string"),
        ):
            self.row(False, True)

    def test_invalid_existence_type_fails(self):
        with self.assertRaisesRegex(ValueError, "boolean scope"):
            self.row(True, 1)
