import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_asr_training import gold_by_hash, split_sources


def row(source, audio, history=()):
    return {
        "id": source,
        "audio": audio,
        "audio_text": "synthetic transcript",
        "history": [
            {"role": "user", "audio": a, "audio_text": "synthetic transcript"}
            for a in history
        ],
    }


class ASRTrainingBundleTests(unittest.TestCase):
    def test_split_groups_history_and_shared_audio_bytes(self):
        rows = [row(str(i), f"{i}.wav") for i in range(20)]
        rows[0]["history"] = row("unused", "unused", ["shared.wav"])["history"]
        hashes = {r["audio"]: r["audio"] for r in rows}
        hashes["shared.wav"] = hashes["1.wav"]
        split = split_sources(rows, hashes)
        self.assertEqual(split, split_sources(list(reversed(rows)), hashes))
        heldout = set(split["train-heldout"])
        self.assertEqual("0" in heldout, "1" in heldout)
        self.assertFalse(set(split["train"]) & heldout)
        self.assertEqual(set(split["train"]) | heldout, {r["id"] for r in rows})

    def test_exact_ten_percent_for_independent_sources(self):
        rows = [row(str(i), f"{i}.wav") for i in range(1080)]
        split = split_sources(rows, {r["audio"]: r["audio"] for r in rows})
        self.assertEqual(len(split["train-heldout"]), 108)

    def test_all_connected_sources_and_conflicting_gold_are_rejected(self):
        rows = [row("a", "a.wav"), row("b", "b.wav")]
        hashes = {"a.wav": "same", "b.wav": "same"}
        with self.assertRaises(ValueError):
            split_sources(rows, hashes)
        rows[1]["audio_text"] = "conflicting transcript"
        with self.assertRaises(ValueError):
            gold_by_hash(rows, hashes)
