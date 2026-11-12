import hashlib
import unittest

from v22_asr_manifest import records, source_fold


class ManifestTests(unittest.TestCase):
    def test_source_isolation_and_exact_transcripts(self):
        rows = [
            {
                "id": "train_1",
                "audio": "audio/a.wav",
                "audio_text": "  3 mét, nghen! ",
                "history": [
                    {"role": "user", "audio": "audio/h.wav", "audio_text": "Dì Hạnh"}
                ],
            },
            {"id": "train_2", "audio": "audio/b.wav", "audio_text": "Kevin Park"},
        ]
        result = records(rows, {"train_1"})
        self.assertEqual(
            [r["split"] for r in result], ["ASR_DEV", "ASR_DEV", "ASR_TRAIN"]
        )
        self.assertEqual(result[1]["text"], "  3 mét, nghen! ")
        self.assertEqual(result[0]["fold"], result[1]["fold"])
        self.assertEqual(result[0]["turn"], 0)
        self.assertEqual(result[1]["turn"], "current")
        self.assertEqual(
            source_fold("train_1"), int(hashlib.sha1(b"train_1").hexdigest(), 16) % 2
        )

    def test_rejects_public_unknown_dev_and_reused_clips(self):
        row = {"id": "public_1", "audio": "audio/a.wav", "audio_text": "x"}
        with self.assertRaises(ValueError):
            records([row], set())
        row["id"] = "train_1"
        with self.assertRaises(ValueError):
            records([row], {"train_missing"})
        with self.assertRaises(ValueError):
            records([row, dict(row, id="train_2")], set())


if __name__ == "__main__":
    unittest.main()
