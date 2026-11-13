import json
import tempfile
import unittest
from pathlib import Path

from v22_asr_sanity import MANIFEST, digest, measure, prepare, verify


class SanityTests(unittest.TestCase):
    def public(self, root):
        public = root / "public_test"
        (public / "audio").mkdir(parents=True)
        rows = []
        for sample in range(11):
            refs = [f"audio/{sample}-{turn}.wav" for turn in (0, 1)]
            for ref in refs:
                (public / ref).write_bytes(b"synthetic test audio")
            rows.append(
                {
                    "id": f"public_{sample}",
                    "audio": refs[1],
                    "history": [{"role": "user", "audio": refs[0]}],
                    "audio_text": "MUST_NOT_COPY",
                    "label": "MUST_NOT_COPY",
                }
            )
        (public / "public_test.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in rows)
        )

    def test_frozen_input_contains_twenty_audio_clips_and_no_reference_text(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.public(root)
            output = root / "sanity"
            pin = prepare(root, output)
            result = verify(output, pin)
            self.assertEqual(len(result["clips"]), 20)
            self.assertFalse(result["training"])
            self.assertNotIn("MUST_NOT_COPY", (output / MANIFEST).read_text())
            self.assertEqual(len(list(output.rglob("*.*"))), 21)
            with self.assertRaisesRegex(ValueError, "Never replace"):
                prepare(root, output)
            (output / result["clips"][0]["audio"]).write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "changed"):
                verify(output, pin)

    def test_public_payload_cannot_smuggle_labels_or_escape_audio_directory(self):
        for change in ({"label": "x"}, {"audio": "../private.wav"}):
            with (
                self.subTest(change=change),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary)
                self.public(root)
                output = root / "sanity"
                prepare(root, output)
                manifest = json.loads((output / MANIFEST).read_text())
                manifest["clips"][0].update(change)
                (output / MANIFEST).write_text(json.dumps(manifest))
                with self.assertRaisesRegex(ValueError, "changed|other fields"):
                    verify(output, digest(output / MANIFEST))

    def test_measures_one_batch_per_source_with_load_outside_clock(self):
        class ASR:
            def __init__(self):
                self.samples = []

            def begin_sample(self, paths):
                self.samples.append(paths)

            def transcribe(self, path, deadline):
                return "nhắc tôi uống nước"

        asr = ASR()
        manifest = {
            "clips": [
                {"source_id": source, "audio": str(index)}
                for index, source in enumerate(["a", "a", "b"])
            ]
        }
        ticks = iter([1, 3, 4, 5])
        rows, seconds = measure("root", manifest, asr, clock=lambda: next(ticks))
        self.assertEqual(seconds, 3)
        self.assertEqual([len(paths) for paths in asr.samples], [2, 1])
        self.assertEqual([row["seconds"] for row in rows], [1, 1, 1])


if __name__ == "__main__":
    unittest.main()
