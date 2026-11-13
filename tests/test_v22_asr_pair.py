import copy
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

from v22_asr_pair import commands, digest, locate_candidate, run_commands, selected_asr


class PairPreparationTests(unittest.TestCase):
    def test_second_candidate_queues_on_same_gpu_with_one_shared_control(self):
        command = [
            sys.executable,
            "-c",
            (
                "import json,os,time; start=time.monotonic(); time.sleep(.2); "
                "print(json.dumps(dict(start=start,end=time.monotonic(),gpu=os.environ['CUDA_VISIBLE_DEVICES'])))"
            ),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            run_commands(
                [
                    ("0", "candidate", command),
                    ("1", "control", command),
                    ("0", "second", command),
                ],
                os.environ,
                time.monotonic() + 10,
                temporary,
            )
            rows = {
                name: json.loads((Path(temporary) / (name + ".log")).read_text())
                for name in ("candidate", "control", "second")
            }
            self.assertGreaterEqual(rows["second"]["start"], rows["candidate"]["end"])
            self.assertEqual([rows[name]["gpu"] for name in rows], ["0", "1", "0"])
            self.assertLess(rows["control"]["start"], rows["second"]["start"])

    def test_shared_budget_stops_active_and_queued_candidates(self):
        with tempfile.TemporaryDirectory() as temporary:
            commands = [
                ("0", name, [sys.executable, "-c", "import time;time.sleep(10)"])
                for name in ("candidate", "second")
            ]
            with self.assertRaisesRegex(TimeoutError, "budget exhausted"):
                run_commands(commands, os.environ, time.monotonic() + 0.05, temporary)
            self.assertFalse((Path(temporary) / "second.log").exists())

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
