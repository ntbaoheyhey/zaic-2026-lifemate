import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from c_asr_fusion import fusion_context


class FusionTests(unittest.TestCase):
    def test_default_off_and_empty_fallback(self):
        ctx = {"entities": ["Ocean View"]}
        self.assertEqual(fusion_context("", "heard", ctx), ("", []))
        self.assertEqual(fusion_context("", "heard", ctx, enabled=True)[0], "heard")
        self.assertEqual(fusion_context("heard", "", ctx, enabled=True), ("heard", []))

    def test_unique_runtime_entity_can_choose_secondary(self):
        left = "please book the Ocean Blue room for today"
        right = "please book the Ocean View room for today"
        self.assertEqual(
            fusion_context(left, right, {"entities": ["Ocean View"]}, enabled=True)[0],
            right,
        )
        for ctx in [{"entities": []}, {"entities": ["Ocean View", "Ocean Blue"]}]:
            self.assertEqual(fusion_context(left, right, ctx, enabled=True), (left, []))

    def test_no_digit_number_word_or_negation_drift(self):
        for old, new in [("2", "3"), ("hai", "ba"), ("không", ""), ("thôi", "nữa")]:
            left = f"choose the Ocean Blue room for {old} people tonight"
            right = f"choose the Ocean View room for {new} people tonight"
            self.assertEqual(
                fusion_context(left, right, {"entities": ["Ocean View"]}, enabled=True),
                (left, []),
            )

    def test_unrelated_or_large_rewrite_is_not_supported(self):
        left = "please reserve a different hotel far away tonight"
        right = "go to Ocean View and cancel everything now"
        self.assertEqual(
            fusion_context(left, right, {"entities": ["Ocean View"]}, enabled=True),
            (left, []),
        )
        self.assertEqual(
            fusion_context(
                "Ocean Blue", "Ocean View", {"entities": ["Ocean View"]}, enabled=True
            ),
            ("Ocean Blue", []),
        )


if __name__ == "__main__":
    unittest.main()
