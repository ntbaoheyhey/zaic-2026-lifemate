import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from v22_asr_train import Collator
from v23_asr_augmentation import (
    PROFILE,
    SPEC_AUGMENT,
    TrainingAugmentation,
    validate_arguments,
    validate_config,
)


def transform(audio, rng, *, enabled):
    assert enabled
    gain = float(rng.uniform(0.01, 0.5))
    return audio * gain, {"raw": False, "speed": 1.0, "effective_gain_db": gain}


class AugmentationTests(unittest.TestCase):
    def test_dev_bypasses_waveform_augmentation_and_preserves_rng(self):
        raw = np.ones(8, dtype=np.float32)
        augmentation = TrainingAugmentation(transform, {"seed": 231113})
        before = augmentation.state_dict()
        processor = SimpleNamespace(feature_extractor=lambda audio, **kw: {"audio": audio})
        collator = Collator(processor, ".", False, waveform_augmentation=augmentation)
        with patch("v22_asr_train.read_audio", return_value=raw) as read:
            batch = collator([{"audio": "example.wav"}], training=False, labels=False)
            self.assertIs(batch["audio"][0], raw)
            self.assertEqual(read.call_args.args[1], 1)
            self.assertEqual(augmentation.state_dict(), before)
            trained = collator([{"audio": "example.wav"}], training=True, labels=False)
            self.assertEqual(read.call_args.args[1], 1)
            self.assertLess(float(trained["audio"][0].max()), 0.5)
            self.assertEqual(augmentation.counts["seen"], 1)

    def test_default_training_retains_legacy_speed_choices(self):
        processor = SimpleNamespace(feature_extractor=lambda audio, **kw: {"audio": audio})
        with (
            patch("v22_asr_train.random.choice", return_value=0.9) as choice,
            patch("v22_asr_train.read_audio", return_value=np.ones(8)) as read,
        ):
            Collator(processor, ".", False)([{"audio": "example.wav"}], labels=False)
            choice.assert_called_once_with([0.9, 1.0, 1.1])
            self.assertEqual(read.call_args.args[1], 0.9)

    def test_resume_reproduces_the_next_waveform_and_bounded_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipts.jsonl"
            augmentation = TrainingAugmentation(transform, {"seed": 231113}, path)
            raw = np.ones(8, dtype=np.float32)
            for _ in range(63):
                augmentation(raw)
            state = augmentation.state_dict()
            expected = augmentation(raw)
            resumed = TrainingAugmentation(transform, {"seed": 231113})
            resumed.load_state_dict(state)
            np.testing.assert_array_equal(resumed(raw), expected)
            for _ in range(10):
                augmentation(raw)
            records = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual(len(records), 64)
            self.assertNotIn("clip", records[0])
            self.assertNotIn("text", records[0])
            with self.assertRaises(ValueError):
                TrainingAugmentation(transform, {"seed": 1}).load_state_dict(state)
            with self.assertRaises(ValueError):
                resumed.load_state_dict(None)

    def test_only_approved_train_scope_with_unchanged_dev(self):
        args = SimpleNamespace(candidate="W-PM", mode="screen", epochs=4,
                               world_size=1, lr_multiplier=1, save_resume=True)
        self.assertEqual(validate_arguments(args), "ASR_TRAIN4502")
        self.assertEqual(validate_arguments(SimpleNamespace(**{**vars(args), "mode": "final"})), "ASR_ALL5036")
        for key, value in [("candidate", "W-PL"),
                           ("mode", "crossfit"), ("epochs", 6),
                           ("world_size", 2), ("save_resume", False),
                           ("allow_weights_only", True)]:
            changed = SimpleNamespace(**{**vars(args), key: value})
            with self.assertRaises(ValueError):
                validate_arguments(changed)

    def test_pins_and_leak_flag_checked_before_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pins = {}
            for name in ["c_train_augmentation.py", "c_audio_preproc.py"]:
                (root/name).write_text("unused CPU fixture\n")
                pins[name] = hashlib.sha256((root/name).read_bytes()).hexdigest()
            config = {"id": PROFILE, "leak_check": "pass", "seed": 231113,
                      "training_scope": "ASR_TRAIN4502",
                      "specaugment": SPEC_AUGMENT, "files_sha256": pins}
            self.assertEqual(validate_config(config, root)["seed"], 231113)
            with self.assertRaises(ValueError):
                validate_config({**config, "leak_check": "pending"}, root)
            with self.assertRaises(ValueError):
                validate_config({**config, "training_scope": "all5036"}, root)
            final_config = {**config, "training_scope": "ASR_ALL5036"}
            with self.assertRaises(ValueError):
                validate_config(final_config, root)
            with self.assertRaises(ValueError):
                validate_config(config, root, "ASR_ALL5036")
            self.assertEqual(validate_config(final_config, root, "ASR_ALL5036")["training_scope"], "ASR_ALL5036")
            (root/"c_train_augmentation.py").write_text("changed\n")
            with self.assertRaises(ValueError):
                validate_config(config, root)


if __name__ == "__main__":
    unittest.main()
