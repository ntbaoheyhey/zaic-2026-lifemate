import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v26_g1_errors import sha
from v26_g1_replay import checked_pool


class G1ReplayTest(unittest.TestCase):
    def test_parent_pin_and_mask_are_enforced(self):
        row = {
            "id": "train_1",
            "parent_id": "train_1",
            "kind": "gold",
            "function_masked": False,
            "messages": [],
            "tools": [],
        }
        rendered = {"input_ids": [1, 2], "labels": [-100, 2], "spans": []}
        target = {k: v for k, v in row.items() if k not in ("messages", "tools")}
        target.update(rendered)
        with tempfile.TemporaryDirectory() as tmp:
            messages, training = Path(tmp) / "messages", Path(tmp) / "training"
            messages.write_text(json.dumps(row) + "\n")
            training.write_text(json.dumps(target) + "\n")
            with patch("v26_g1_replay.render_trajectory", return_value=rendered):
                actual, tokens = checked_pool(messages, training, sha(training), None)
                self.assertEqual(actual, [row])
                self.assertEqual(tokens, 2)
                with self.assertRaisesRegex(ValueError, "exact parent"):
                    checked_pool(messages, training, "wrong pin", None)
            changed = {**rendered, "labels": [1, 2]}
            with (
                patch("v26_g1_replay.render_trajectory", return_value=changed),
                self.assertRaisesRegex(ValueError, "tokens/masks"),
            ):
                checked_pool(messages, training, sha(training), None)
            messages.write_text(json.dumps({**row, "split": "public_test"}) + "\n")
            with self.assertRaisesRegex(ValueError, "Test data"):
                checked_pool(messages, training, sha(training), None)

    def test_unpaired_row_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            messages, training = Path(tmp) / "messages", Path(tmp) / "training"
            messages.write_text("{}\n")
            training.write_text("")
            with self.assertRaises(ValueError):
                checked_pool(messages, training, sha(training), None)


if __name__ == "__main__":
    unittest.main()
