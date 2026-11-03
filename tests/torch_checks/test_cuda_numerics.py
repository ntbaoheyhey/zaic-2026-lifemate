import unittest

import torch

from lifemate.numerics import FiniteLogits


class NumericalGuardTests(unittest.TestCase):
    def test_valid_scores_are_unchanged_including_masks(self):
        scores = torch.tensor([[0.0, -float("inf"), 2.0]], dtype=torch.float16)
        self.assertIs(FiniteLogits()(None, scores), scores)

    def test_nan_overflow_and_fully_masked_rows_fail(self):
        for values in ([0.0, float("nan")], [0.0, float("inf")], [-float("inf")]):
            with self.subTest(values=values), self.assertRaises(FloatingPointError):
                FiniteLogits()(None, torch.tensor([values], dtype=torch.float16))
