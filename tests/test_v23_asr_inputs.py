import json
import tempfile
import unittest
from pathlib import Path

from v23_asr_inputs import digest, pinned_asr_data


class ASRInputsTests(unittest.TestCase):
    def source(self, root, name):
        path = root / name
        path.mkdir()
        (path / "audio.wav").write_bytes(b"immutable train audio fixture")
        row = {"clip": "train/example.wav", "source_id": "example", "turn": 0,
               "split": "ASR_TRAIN", "audio": "audio.wav",
               "sha256": digest(path / "audio.wav")}
        (path / "clips.jsonl").write_text(json.dumps(row) + "\n")
        return path, digest(path / "clips.jsonl"), [{k: row[k] for k in ("clip", "source_id", "turn")}]

    def test_identical_dataset_and_notebook_mounts_are_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, pin, rows = self.source(root, "dataset")
            self.source(root, "notebook")
            data, selected, receipt = pinned_asr_data(root, pin, rows, "ASR_TRAIN", root / "unpack")
            self.assertEqual(data, first.resolve())
            self.assertEqual(len(selected), 1)
            self.assertEqual(receipt["matching_manifests"], 2)
            self.assertEqual(receipt["verified_audio_clips"], 1)

    def test_metadata_only_copy_cannot_hide_missing_or_changed_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, pin, rows = self.source(root, "a")
            second, _, _ = self.source(root, "b")
            (first / "audio.wav").unlink()
            data, _, receipt = pinned_asr_data(root, pin, rows, "ASR_TRAIN", root / "unpack")
            self.assertEqual(data, second.resolve())
            self.assertEqual(receipt["rejected_audio_roots"], 1)
            (second / "audio.wav").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "No complete ASR mount"):
                pinned_asr_data(root, pin, rows, "ASR_TRAIN", root / "unpack")

    def test_source_and_split_mismatch_are_rejected_before_use(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, pin, rows = self.source(root, "dataset")
            for selected, split in [(rows, "ASR_DEV"),
                                    ([{**rows[0], "source_id": "different"}], "ASR_TRAIN")]:
                with self.assertRaisesRegex(ValueError, "source or split"):
                    pinned_asr_data(root, pin, selected, split, root / "unpack")


if __name__ == "__main__":
    unittest.main()
