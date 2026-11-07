import copy
import unittest

from audit_v16_expansion import PANELS, audit


class ExpansionLeakageTests(unittest.TestCase):
    def test_parent_near_duplicate_excludes_every_variant_and_short_exact_is_caught(
        self,
    ):
        train = [
            {
                "id": "a",
                "audio_text": "one two three four five six seven eight nine ten",
            },
            {"id": "b", "audio_text": "yes"},
        ]
        original = {"partitions": {"train": ["a", "b"]}}
        pools = {
            "R3": [
                {"id": "a1", "source_id": "a", "item": {"request": "changed names"}}
            ],
            "R4": [
                {"id": "a2", "source_id": "a", "item": {"request": "another change"}},
                {"id": "b1", "source_id": "b", "item": {"request": "yes"}},
            ],
        }
        panels = {p: [{"id": p, "audio_text": "unrelated text"}] for p in PANELS}
        panels["H150"][0]["audio_text"] = train[0]["audio_text"] + " eleven"
        panels["dev-B"][0]["audio_text"] = "YES!"
        report, details, eligible = audit(pools, train, original, panels)
        self.assertEqual(report["excluded_sources"], 2)
        self.assertEqual(eligible, {"R3": [], "R4": []})
        self.assertIn(("H150", "near"), details[0]["reasons"])
        self.assertTrue(report["text_audit_complete"])
        self.assertFalse(report["training_authorized"])
        missing = copy.deepcopy(panels)
        del missing["public"][0]["audio_text"]
        self.assertFalse(
            audit(pools, train, original, missing)[0]["text_audit_complete"]
        )

    def test_source_identity_is_enforced_even_after_text_changes(self):
        train = [{"id": "held", "audio_text": "original request"}]
        original = {"partitions": {"train": ["held"]}}
        pools = {
            "R4": [
                {
                    "id": "variant",
                    "source_id": "held",
                    "item": {"request": "different request"},
                }
            ]
        }
        panels = {p: [{"id": p, "audio_text": "unrelated text"}] for p in PANELS}
        panels["H150"][0]["id"] = "held"
        self.assertIn(
            ("H150", "source_id"),
            audit(pools, train, original, panels)[1][0]["reasons"],
        )
        pools["R4"][0]["source_id"] = "outside"
        with self.assertRaises(ValueError):
            audit(pools, train, original, panels)
