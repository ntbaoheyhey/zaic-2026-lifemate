"""Explicit serving counts scale every hit; they do not select by original yield."""

import copy
import importlib
import unittest
from pathlib import Path
from unittest.mock import patch


class RecipeServingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bank_dir = Path(__file__).resolve().parents[1] / "work/c-synth/c38-banks"
        if not bank_dir.exists():
            raise unittest.SkipTest("C recipe-serving banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(bank_dir)
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_recipe_servings")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, scaled, seed=4800000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG, banks or self.banks, "recipes",
            "syn-c-c99-000701" if scaled else "syn-c-c99-000700", seed,
            self.templates, scaled=scaled, fixture_sid="syn-c-c99-000700",
            wording_seed=seed + int(scaled),
        )

    def test_scaling_all_hits_leaves_catalogue_unchanged(self):
        observed_counts = set()
        fractional = False
        for seed in range(4800000, 4800040):
            original, scaled = self.row(False, seed), self.row(True, seed)
            self.assertEqual(original["environment"], scaled["environment"])
            self.assertEqual(original["state_hash_final"], scaled["state_hash_final"])
            self.assertEqual(original["meta"]["contrast_group"], scaled["meta"]["contrast_group"])
            requested = scaled["meta"]["recipe_servings"]["servings"]
            observed_counts.add(requested)
            source = {r["id"]: r for r in scaled["environment"]["recipes"]["recipes"]}
            first = original["label"]["tool_results"][0]["recipes"]
            second = scaled["label"]["tool_results"][0]["recipes"]
            self.assertEqual([r["id"] for r in first], [r["id"] for r in second])
            self.assertEqual(len(second), 3)
            self.assertEqual({r["servings"] for r in first}, {2, 4, 6})
            self.assertTrue(all(r["servings"] == requested for r in second))
            for result in second:
                base = source[result["id"]]
                for before, after in zip(base["ingredients"], result["ingredients"], strict=True):
                    if isinstance(before["quantity"], str):
                        self.assertEqual(after, before)
                    else:
                        expected = round(before["quantity"] * requested / base["servings"], 1)
                        self.assertEqual(after["quantity"], expected)
                        fractional |= after["quantity"] % 1 != 0
            for row in (original, scaled):
                self.assertEqual(len(row["label"]["tool_calls"]), 1)
                env, before, _ = self.runtime.replay(row)
                self.assertEqual(env.get_state(), before)
                self.assertTrue(self.validator.worker((self.runtime.render(row), "trainer"))["pass"])
            self.assertNotIn("servings", original["label"]["tool_calls"][0]["arguments"])
        self.assertEqual(observed_counts, {1, 3, 5, 7})
        self.assertTrue(fractional)

    def test_wording_does_not_select_labels(self):
        banks = copy.deepcopy(self.banks)
        for mode in ("original", "scaled"):
            banks["recipes"]["recipe_servings"][mode] = [
                "Bạn ơi, " + text for text in banks["recipes"]["recipe_servings"][mode]
            ]
        for scaled in (False, True):
            first, second = self.row(scaled), self.row(scaled, banks=banks)
            self.assertNotEqual(first["audio_text"], second["audio_text"])
            for key in ("label", "environment", "state_hash_final"):
                self.assertEqual(first[key], second[key])

    def test_catalog_change_cannot_silently_require_optional_count(self):
        changed = copy.deepcopy(self.runtime.SPECS["recipes.search"])
        changed["parameters"]["required"].append("servings")
        with (
            patch.dict(self.runtime.SPECS, {"recipes.search": changed}),
            self.assertRaisesRegex(ValueError, "remain optional"),
        ):
            self.row(False)

    def test_invalid_mode_type_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "boolean"):
            self.row(1)
