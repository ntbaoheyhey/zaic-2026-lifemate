import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from asr_slot_audit import (
    audit_sample,
    check_selection,
    normalize_tokens,
    present,
    scalar_slots,
)


class ASRSlotAuditTests(unittest.TestCase):
    def test_basic_vietnamese_quantities_and_whole_number_boundaries(self):
        for value, spoken in [
            (21, "hai mươi mốt"),
            (15, "mười lăm"),
            (104, "một trăm linh bốn"),
            (150000, "một trăm năm mươi nghìn"),
            (2500000, "hai triệu năm trăm ngàn"),
            (1.5, "một phẩy năm"),
        ]:
            with self.subTest(value=value):
                self.assertTrue(present(value, [spoken]))
        self.assertFalse(present(20, ["một trăm hai mươi"]))
        self.assertFalse(present(20, ["hai mươi mốt"]))
        self.assertFalse(present(1, ["11"]))
        self.assertFalse(present(1.5, ["1.6"]))

    def test_numeric_punctuation_and_leading_zero_identifiers(self):
        self.assertTrue(present(150000, ["150.000 đồng"]))
        self.assertTrue(present(1.5, ["1,5 kg"]))
        self.assertFalse(present("0012", ["12"]))
        self.assertTrue(present("0012", ["mã 0012"]))
        self.assertEqual(normalize_tokens("năm trăm linh năm"), ["505"])

    def test_names_use_token_boundaries_and_never_cross_turns(self):
        self.assertTrue(present("Đà Nẵng", ["ĐÀ NẴNG!"]))
        self.assertFalse(present("An", ["Anh"]))
        self.assertFalse(present("Minh An", ["Minh", "An"]))
        self.assertFalse(present("", [""]))

    def test_recursive_slots_exclude_fuzzy_null_and_boolean(self):
        args = {
            "text": "free text",
            "items": [{"count": 3, "note": "fuzzy"}],
            "ok": True,
            "null": None,
        }
        schema = {
            "properties": {
                "text": {"x-match": "fuzzy"},
                "items": {"items": {"properties": {"note": {"x-match": "fuzzy"}}}},
            }
        }
        self.assertEqual(list(scalar_slots(args, schema)), [(("items", 0, "count"), 3)])

    def fixture(self):
        return (
            {
                "id": "synthetic",
                "audio": "last.wav",
                "audio_text": "gửi ba hộp",
                "history": [
                    {
                        "role": "user",
                        "audio": "first.wav",
                        "audio_text": "người nhận Minh An",
                    },
                    {
                        "role": "assistant",
                        "text": "SECRET",
                        "tool_results": {"hidden": "SECRET"},
                    },
                ],
                "label": {
                    "tool_calls": [
                        {
                            "name": "demo.send",
                            "arguments": {
                                "name": "Minh An",
                                "count": 3,
                                "ref": "SECRET",
                            },
                        }
                    ]
                },
                "final_state": "SECRET",
            },
            {
                "demo.send": {
                    "parameters": {"properties": {"name": {}, "count": {}, "ref": {}}}
                }
            },
        )

    def test_lost_slot_separate_from_inferred_or_hidden_reference(self):
        row, catalog = self.fixture()
        before = copy.deepcopy(row)
        result = audit_sample(
            row, catalog, {"last.wav": "gửi bốn hộp", "first.wav": "người nhận Minh An"}
        )
        self.assertFalse(result["eligible"])
        self.assertEqual(
            [(s["in_gold"], s["in_asr"], s["lost_by_asr"]) for s in result["slots"]],
            [(True, True, False), (True, False, True), (False, False, False)],
        )
        self.assertEqual(row, before)

    def test_history_and_empty_targets(self):
        row, catalog = self.fixture()
        del row["label"]["tool_calls"][0]["arguments"]["ref"]
        transcripts = {"last.wav": "gửi 3 hộp", "first.wav": "người nhận Minh An"}
        self.assertTrue(audit_sample(row, catalog, transcripts)["eligible"])
        row["label"]["tool_calls"] = []
        self.assertTrue(audit_sample(row, catalog, transcripts)["eligible"])

    def test_missing_transcript_and_unknown_schema_fail_closed(self):
        row, catalog = self.fixture()
        with self.assertRaisesRegex(ValueError, "Missing"):
            audit_sample(row, catalog, {"last.wav": "gửi ba hộp"})
        with self.assertRaisesRegex(ValueError, "Unknown"):
            audit_sample(row, {}, {"last.wav": "gửi ba hộp", "first.wav": "Minh An"})

    def test_selection_blocks_original_dev_in_training_and_overlaps(self):
        original = {
            "dataset_sha256": "h",
            "partitions": {"train": ["t", "h"], "dev": ["d"], "validation": ["v"]},
        }
        manifest = {
            "dataset_sha256": "h",
            "partitions": {"train": ["t"], "train-heldout": ["h"], "dev-A": ["d"]},
        }
        for partition in manifest["partitions"]:
            check_selection(manifest, original, partition)
        manifest["partitions"]["train"] = ["d"]
        with self.assertRaisesRegex(ValueError, "outside"):
            check_selection(manifest, original, "train")
        manifest["partitions"]["train"] = ["h"]
        with self.assertRaisesRegex(ValueError, "overlaps"):
            check_selection(manifest, original, "train-heldout")


if __name__ == "__main__":
    unittest.main()
