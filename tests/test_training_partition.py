import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_training_partition import normalize, prepare


def fixture():
    texts = {
        "t1": "Tạo một ghi chú về bài tập lập trình hôm nay",
        "t2": "  tạo MỘT ghi chú về bài tập lập trình hôm nay! ",
        "t3": "Mở lịch xem cuộc họp tuần tới",
        "t4": "Chào bạn",
        "t5": "Tạo lời nhắc mua sữa vào chiều thứ bảy tuần này lúc năm giờ",
        "a": "Tạo lời nhắc mua sữa vào chiều thứ bảy tuần này lúc năm giờ nhé",
        "b": "CHÀO BẠN!",
        "v": "Kiểm tra danh bạ người quen",
    }
    rows = [{"id": sid, "audio_text": text} for sid, text in texts.items()]
    original = {
        "dataset_sha256": "synthetic",
        "partitions": {
            "train": ["t1", "t2", "t3", "t4", "t5"],
            "dev": ["a", "b"],
            "validation": ["v"],
        },
    }
    dev = {
        "dataset_sha256": "synthetic",
        "partitions": {"dev-A": ["a"], "dev-B": ["b"]},
    }
    return rows, original, dev


class TrainingPartitionTests(unittest.TestCase):
    def test_removes_exact_and_near_duplicates_without_heldout_training(self):
        rows, original, dev = fixture()
        manifest, report, removed = prepare(rows, original, dev)
        self.assertEqual({r["id"] for r in removed}, {"t4", "t5"})
        parts = manifest["partitions"]
        self.assertEqual(
            set(parts["train"] + parts["train-heldout"]), {"t1", "t2", "t3"}
        )
        self.assertFalse(set(parts["train"]) & set(parts["train-heldout"]))
        self.assertEqual(
            report["matches_by_partition"], {"dev-A": 1, "dev-B": 1, "validation": 0}
        )
        self.assertFalse(report["gate_g3_passed"])

    def test_groups_duplicates_and_is_order_independent(self):
        rows, original, dev = fixture()
        left = prepare(rows, original, dev)
        right = prepare(list(reversed(rows)), original, dev)
        self.assertEqual(left, right)
        parts = left[0]["partitions"]
        self.assertEqual("t1" in parts["train"], "t2" in parts["train"])

    def test_labels_and_hidden_state_have_no_effect(self):
        rows, original, dev = fixture()
        expected = prepare(rows, original, dev)
        poisoned = copy.deepcopy(rows)
        for row in poisoned:
            row.update(
                {
                    "label": {"tool_calls": "DO_NOT_READ_LABEL"},
                    "final_state": "SECRET_SENTINEL",
                }
            )
        self.assertEqual(prepare(poisoned, original, dev), expected)
        self.assertNotIn("SECRET_SENTINEL", str(expected))

    def test_rejects_overlap_missing_ids_and_provenance_mismatch(self):
        rows, original, dev = fixture()
        broken = copy.deepcopy(original)
        broken["partitions"]["train"].append("a")
        with self.assertRaisesRegex(ValueError, "overlap"):
            prepare(rows, broken, dev)
        with self.assertRaisesRegex(ValueError, "cover"):
            prepare(rows[:-1], original, dev)
        dev["dataset_sha256"] = "changed"
        with self.assertRaisesRegex(ValueError, "provenance"):
            prepare(rows, original, dev)

    def test_requires_complete_dev_partition_and_valid_threshold(self):
        rows, original, dev = fixture()
        dev["partitions"]["dev-B"] = ["a"]
        with self.assertRaisesRegex(ValueError, "partition"):
            prepare(rows, original, dev)
        with self.assertRaisesRegex(ValueError, "threshold"):
            prepare(rows, original, dev, threshold=0)

    def test_normalization_preserves_digits_and_vietnamese(self):
        self.assertEqual(normalize("  ĐẶT hẹn 15:30! "), "đặt hẹn 15 30")


if __name__ == "__main__":
    unittest.main()
