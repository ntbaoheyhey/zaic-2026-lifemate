import collections
import math
import unittest
from unittest.mock import patch

from l10_dynamic_fewshot import DynamicBank
from p11_mmr_quota import MMRQuotaBank

ITEM = {
    "context": {"installed_apps": {"alarm": {"tools": ["alarm.create"]}}},
    "request": "báo thức",
    "history": [],
}


def fixture(records):
    bank = object.__new__(MMRQuotaBank)
    rows = [{"id": name, "actual_calls": calls} for name, _, _, calls in records]
    bank.docs = {
        name: collections.Counter(words.split()) for name, words, _, _ in records
    }
    bank.norms = {
        name: math.sqrt(sum(v * v for v in doc.values()))
        for name, doc in bank.docs.items()
    }
    scores = {name: value for name, _, value, _ in records}
    bank.score = lambda query, row: scores[row["id"]]
    return bank, rows


class MMRQuotaTests(unittest.TestCase):
    def test_promotes_novel_demo_over_near_duplicate(self):
        bank, rows = fixture([
            ("nearest", "alarm morning", 10, 1),
            ("duplicate", "alarm morning", 9, 1),
            ("novel", "contact search", 8, 1),
        ])
        with patch.object(DynamicBank, "candidates", return_value=rows) as parent:
            result = bank.candidates(ITEM, {"alarm.create"}, "self")
        self.assertEqual([r["id"] for r in result], ["nearest", "novel", "duplicate"])
        parent.assert_called_once_with(ITEM, {"alarm.create"}, "self")
        self.assertEqual([r["id"] for r in rows], ["nearest", "duplicate", "novel"])

    def test_empty_filter_runs_after_full_mmr_ranking(self):
        bank, rows = fixture([
            ("empty-nearest", "alarm", 10, 0),
            ("empty-novel", "contacts", 9, 0),
            ("call-contacts", "contacts", 8, 1),
            ("call-calendar", "calendar", 7, 1),
        ])
        with patch.object(DynamicBank, "candidates", return_value=rows):
            result = bank.candidates(ITEM, {"alarm.create"}, "self")
        # The removed empty-novel still influences novelty during MMR ranking.
        self.assertEqual(
            [r["id"] for r in result],
            ["empty-nearest", "call-calendar", "call-contacts"],
        )
        self.assertEqual(sum(not row["actual_calls"] for row in result), 1)

    def test_zero_scores_empty_vectors_and_ties_preserve_original_order(self):
        bank, rows = fixture([
            ("z", "", 0, 1), ("y", "", 0, 1), ("x", "", 0, 1),
        ])
        with patch.object(DynamicBank, "candidates", return_value=rows):
            self.assertEqual(bank.candidates(ITEM, set(), "self"), rows)
        with patch.object(DynamicBank, "candidates", return_value=[]):
            self.assertEqual(bank.candidates(ITEM, set(), "self"), [])


if __name__ == "__main__":
    unittest.main()
