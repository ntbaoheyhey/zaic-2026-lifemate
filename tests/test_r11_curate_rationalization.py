import copy
import unittest

from r11_curate_rationalization import row_digest, select_reviewed


class CurateRationalizationTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {"id": "exact", "steps": [{"text": "sữa không đường"}]},
            {"id": "omission", "steps": [{"text": "sữa"}]},
            {"id": "equivalent", "steps": [{"text": "Sữa không đường"}]},
        ]
        self.audit = {
            "input_and_observation_replay_verified": True,
            "details": [
                {"id": row["id"], "exact_gold_calls": index == 0}
                for index, row in enumerate(self.rows)
            ],
        }
        self.reviews = [
            {
                "id": row["id"],
                "row_sha256": row_digest(row),
                "keep": index == 2,
                "reason": "Missing required qualifier"
                if index == 1
                else "Only capitalization differs",
            }
            for index, row in enumerate(self.rows)
            if index
        ]

    def test_omission_excluded_without_repairing_or_reordering_targets(self):
        original = copy.deepcopy(self.rows)
        kept, _ = select_reviewed(self.rows, self.audit, self.reviews)
        self.assertEqual(kept, [original[0], original[2]])
        self.assertEqual(self.rows, original)

    def test_missing_duplicate_or_unexpected_review_fails_closed(self):
        for reviews in (
            self.reviews[:1],
            self.reviews + self.reviews[:1],
            self.reviews + [{"id": "exact"}],
        ):
            with (
                self.subTest(reviews=reviews),
                self.assertRaisesRegex(ValueError, "exactly once"),
            ):
                select_reviewed(self.rows, self.audit, reviews)

    def test_review_cannot_survive_changed_target_or_observation(self):
        self.rows[2]["steps"][0]["text"] = "sữa có đường"
        with self.assertRaisesRegex(ValueError, "unmodified"):
            select_reviewed(self.rows, self.audit, self.reviews)

    def test_unreplayed_or_incomplete_inventory_rejected(self):
        for mutation in ("unreplayed", "missing", "duplicate"):
            audit = copy.deepcopy(self.audit)
            if mutation == "unreplayed":
                audit["input_and_observation_replay_verified"] = False
            elif mutation == "missing":
                audit["details"].pop()
            else:
                audit["details"].append(audit["details"][0])
            with (
                self.subTest(mutation=mutation),
                self.assertRaisesRegex(ValueError, "inventory"),
            ):
                select_reviewed(self.rows, audit, self.reviews)

    def test_ambiguous_decision_or_empty_reason_rejected(self):
        for key, value in (("keep", "false"), ("reason", " ")):
            reviews = copy.deepcopy(self.reviews)
            reviews[0][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "explain"):
                select_reviewed(self.rows, self.audit, reviews)


if __name__ == "__main__":
    unittest.main()
