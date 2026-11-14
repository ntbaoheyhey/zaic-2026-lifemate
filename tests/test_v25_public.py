import copy
import unittest

from v25_public import public_spec, validate_plan


class CardPublicTests(unittest.TestCase):
    def fixture(self):
        original = {
            "alpha": 1,
            "inference_transform": "untied-merge-cache-i10",
            "controller": {"controller": "native", "timeout": 30, "max_tokens": 256},
            "asr_sha256": {"model": "asr"},
            "adapter_sha256": {"adapter": "unchanged"},
        }
        cards = {"path": "cards.json", "sha256": "a" * 64}
        return original, cards

    def test_card_option_is_only_spec_delta_with_same_asr(self):
        original, cards = self.fixture()
        before = copy.deepcopy(original)
        result = public_spec(original, original["asr_sha256"], cards)
        self.assertEqual(original, before)
        self.assertEqual(result["controller"].pop("tool_cards"), cards)
        self.assertEqual(result, before)
        refreshed = public_spec(original, {"model": "new-asr"}, cards)
        self.assertEqual(refreshed["asr_sha256"], {"model": "new-asr"})
        self.assertEqual(refreshed["adapter_sha256"], original["adapter_sha256"])

    def test_parent_cannot_change_alpha_cache_or_already_have_cards(self):
        original, cards = self.fixture()
        for key, value in (
            ("alpha", 0.5),
            ("inference_transform", "unmerged"),
            ("controller", {"tool_cards": cards}),
        ):
            with self.assertRaises(ValueError):
                public_spec({**original, key: value}, original["asr_sha256"], cards)
        with self.assertRaisesRegex(ValueError, "staging-relative"):
            public_spec(original, {}, {**cards, "path": "../cards.json"})

    def test_budget_card_binding_shards_and_no_training_inputs(self):
        original, cards = self.fixture()
        plan = {
            "authorization": "USER-APPROVED v25-D K0",
            "training": False,
            "hard_wall_seconds": 11520,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "shards": [0, 1],
            "samples": 634,
            "tool_cards": cards,
            "pins": {"cards.json": cards["sha256"]},
            "config": {"evaluation_spec": public_spec(original, {}, cards)},
        }
        validate_plan(plan)
        for key, value in (
            ("authorization", "USER-APPROVED v25-D KB"),
            ("training", True),
            ("hard_wall_seconds", 11521),
            ("samples", 633),
            ("shards", [1, 0]),
            ("evaluation_labels_uploaded", True),
            ("final_states_uploaded", True),
            ("pins", {"cards.json": "wrong"}),
            ("pins", {**plan["pins"], "pools/GOLD_ALL.jsonl": "pin"}),
            ("pins", {**plan["pins"], "scoring.jsonl": "pin"}),
            ("config", {"evaluation_spec": original}),
        ):
            with self.assertRaises(ValueError):
                validate_plan({**plan, key: value})


if __name__ == "__main__":
    unittest.main()
