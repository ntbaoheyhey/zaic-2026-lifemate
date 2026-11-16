import hashlib
import unittest

from v13_dfit import select_ids


class DFitSelectionTests(unittest.TestCase):
    def setUp(self):
        self.sources = [f"s{i:04d}" for i in range(803)]
        self.training = [{"source_id": i} for i in self.sources]
        self.original = {"partitions": {"train": self.sources, "dev": ["dev"]}}

    def test_exact_frozen_source_selection_ignores_pair_multiplicity(self):
        chosen = select_ids(self.training, self.original, ["heldout"])
        self.assertEqual(len(chosen), 100)
        expected = sorted(
            self.sources,
            key=lambda s: hashlib.sha256(("v13-dfit-01:" + s).encode()).digest(),
        )[:100]
        self.assertEqual(chosen, expected)
        self.assertEqual(
            chosen,
            select_ids(
                list(reversed(self.training)) + self.training[:20], self.original, []
            ),
        )

    def test_membership_or_any_heldout_overlap_fails(self):
        for rows, original, heldout in [
            (self.training[:-1], self.original, []),
            (self.training, self.original, [self.sources[-1]]),
            (
                self.training,
                {"partitions": {"train": self.sources[:-1], "dev": []}},
                [],
            ),
            (
                self.training,
                {"partitions": {"train": self.sources, "dev": [self.sources[0]]}},
                [],
            ),
        ]:
            with self.assertRaises(ValueError):
                select_ids(rows, original, heldout)


if __name__ == "__main__":
    unittest.main()
