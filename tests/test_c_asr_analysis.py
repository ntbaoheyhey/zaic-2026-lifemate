import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from c_analyze_public import suspects
from c_asr_common import (
    align,
    broken_slots,
    canonical_tokens,
    distance,
    lattice_cer_errors,
    lattice_has_slot,
    slot_inventory,
    span_oracle,
    token_occurrences,
)
from c_check_no_public_leak import grams, scan, scan_text

LEX = {"english": set(), "dialect": set(), "spec": set(), "train": set()}


class LaneCAnalysisTests(unittest.TestCase):
    def test_alignment_minimum_and_boundaries(self):
        self.assertEqual(distance("abc", "axc"), 1)
        self.assertEqual(distance("abc", ""), 3)
        self.assertEqual(distance("", "x"), 1)
        self.assertEqual(align("a", "a"), [("equal", 0, 1, 0, 1)])
        self.assertEqual(distance("kitten", "sitting"), 3)

    def test_numbers_names_and_negation(self):
        for target, text in [
            (21, "hai mươi mốt"),
            (150000, "một trăm năm mươi nghìn"),
            ("Minh An", "MINH AN!"),
        ]:
            self.assertTrue(token_occurrences(target, text))
        self.assertFalse(token_occurrences(20, "hai mươi mốt"))
        self.assertFalse(token_occurrences("An", "Anh"))
        self.assertFalse(token_occurrences(0, "không bật đèn"))
        self.assertEqual(canonical_tokens("17:30"), canonical_tokens("17 giờ 30 phút"))
        self.assertFalse(token_occurrences("0012", "12"))

    def test_slots_only_present_gold_values(self):
        r = {
            "label": {
                "tool_calls": [
                    {
                        "name": "demo.run",
                        "arguments": {
                            "name": "Minh An",
                            "amount": 21,
                            "id": "hidden",
                            "ok": True,
                        },
                    }
                ]
            }
        }
        inv = slot_inventory(r, "gửi Minh An hai mươi mốt", LEX)
        self.assertEqual(len(inv), 2)
        self.assertEqual(
            [s["value"] for s in broken_slots(inv, "gửi Minh Anh 21")], ["Minh An"]
        )

    def test_span_oracle_uses_both_and_cannot_invent_reference(self):
        self.assertEqual(span_oracle("a b c", "a x c", "y b c"), "a b c")
        self.assertNotEqual(span_oracle("a b c", "a x c", "a x c"), "a b c")

    def test_exact_network_oracle(self):
        self.assertEqual(lattice_cer_errors("a b c", "a x c", "y b c"), 0)
        self.assertEqual(lattice_cer_errors("a b c", "a x c", "a x c"), 1)
        self.assertTrue(lattice_has_slot("a b", "a b c", "a x c", "y b c"))
        self.assertFalse(lattice_has_slot("a b", "a b c", "a x c", "a x c"))
        self.assertTrue(
            lattice_has_slot(21, "hai mươi mốt", "hai mươi mốt", "hai mươi hai")
        )

    def test_public_missing_log_is_distinct_from_empty(self):
        missing = suspects(None, "hello", LEX, set(), set(), 2, 1)
        empty = suspects("", "hello", LEX, set(), set(), 2, 1)
        self.assertIsNone(missing["disagreement"])
        self.assertIn("unlogged_transcript", missing["signals"])
        self.assertIn("observed_empty_wpm", empty["signals"])
        self.assertIsNotNone(empty["disagreement"])

    def test_guard_ids_exclusive_grams_and_quarantine(self):
        phrase = "unseen sentinel phrase with six tokens"
        self.assertEqual(scan_text(phrase, grams(phrase))["exclusive_sixgrams"], 1)
        escaped = "".join(f"\\u{ord(c):04x}" for c in phrase)
        self.assertEqual(scan_text(escaped, grams(phrase))["exclusive_sixgrams"], 1)
        identifier = "public_" + str(42)
        self.assertEqual(scan_text(identifier, set())["public_ids"], 1)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            quarantine = root / "analysis-public"
            quarantine.mkdir()
            q = quarantine / "notes.txt"
            q.write_text(identifier)
            safe = root / "safe.py"
            safe.write_text("safe")
            self.assertEqual(len(scan([safe, q], set(), quarantine)), 1)


if __name__ == "__main__":
    unittest.main()
