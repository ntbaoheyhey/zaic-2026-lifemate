import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_asr_pair import commands, digest, locate_candidate, selected_asr


class PairPreparationTests(unittest.TestCase):
    def fixture(self):
        return (
            {
                "mode": "screen",
                "candidate": "W-PM",
                "epoch": 2,
                "clips": 534,
                "train_clips": 4502,
                "cer": 0.08,
                "repo": "released",
                "revision": "pinned",
            },
            {
                "model": "W-PM",
                "epoch": 2,
                "clips": 534,
                "cer": 0.08,
                "passes_screen": True,
            },
        )

    def test_only_the_locally_scored_complete_screen_can_be_selected(self):
        best, score = self.fixture()
        self.assertEqual(selected_asr(best, score)["kind"], "whisper")
        for key, value in (
            ("mode", "final"),
            ("epoch", 3),
            ("clips", 8),
            ("cer", 0.07),
        ):
            changed = {**best, key: value}
            with self.subTest(key=key), self.assertRaises(ValueError):
                selected_asr(changed, score)
        with self.assertRaises(ValueError):
            selected_asr(best, {**score, "passes_screen": False})

    def test_remote_checkpoint_receipt_is_unique_and_cannot_escape(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            model = source / "best"
            model.mkdir(parents=True)
            receipt = source / "best.json"
            receipt.write_text(json.dumps(self.fixture()[0]))
            (model / "model.safetensors").write_bytes(b"tensor fixture")
            selected = {"best_receipt_sha256": digest(receipt)}
            self.assertEqual(locate_candidate(root, selected), model.resolve())
            duplicate = root / "duplicate"
            duplicate.mkdir()
            (duplicate / "best.json").write_bytes(receipt.read_bytes())
            with self.assertRaisesRegex(ValueError, "one exact"):
                locate_candidate(root, selected)
            (duplicate / "best.json").unlink()
            (model / "config.json").symlink_to(duplicate)
            with self.assertRaisesRegex(ValueError, "escapes"):
                locate_candidate(root, selected)

    def test_two_gpu_arms_change_only_asr_and_output(self):
        selected = selected_asr(*self.fixture())
        result = commands(
            Path("stage"),
            Path("train"),
            Path("base"),
            Path("control"),
            Path("candidate"),
            selected,
            Path("out"),
        )
        self.assertEqual(
            [(gpu, arm) for gpu, arm, _ in result],
            [("0", "candidate"), ("1", "control")],
        )
        self.assertEqual(result[0][2][:12], result[1][2][:12])
        self.assertIn("whisper", result[0][2])
        self.assertIn("qwen", result[1][2])
        self.assertNotIn("gold", result[0][2] + result[1][2])
        self.assertEqual(selected, selected_asr(*copy.deepcopy(self.fixture())))


if __name__ == "__main__":
    unittest.main()
