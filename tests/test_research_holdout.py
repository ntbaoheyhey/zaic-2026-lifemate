import unittest

from prepare_research_holdout import select_ids


class ResearchHoldoutTests(unittest.TestCase):
    def test_excludes_duplicate_text_and_preserves_original_train(self):
        rows = [
            {"id": "a", "audio_text": "Xin Chào"},
            {"id": "b", "audio_text": "xin  chào"},
            {"id": "c", "audio_text": "một"},
            {"id": "outside", "audio_text": "hai"},
        ]
        self.assertEqual(select_ids(["a", "b", "c"], rows, {"a"}, 1), (["c"], 1))
        with self.assertRaises(ValueError):
            select_ids(["a", "b", "c"], rows, {"a"}, 2)

    def test_deterministic_without_mutating_ids(self):
        ids = ["a", "b", "c"]
        rows = [{"id": x, "audio_text": x} for x in ids]
        self.assertEqual(
            select_ids(ids, rows, set(), 2), select_ids(ids, rows[::-1], set(), 2)
        )
        self.assertEqual(ids, ["a", "b", "c"])


if __name__ == "__main__":
    unittest.main()
