import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import v22_release_entrypoint as entry
from v22_release_asr import BatchedASR


class ReleaseEntrypointTests(unittest.TestCase):
    def test_batch_covers_history_and_final_once_and_never_reuses_prior_sample(self):
        asr = BatchedASR.__new__(BatchedASR)
        asr.begin_sample(["first.wav", "second.wav", "first.wav"])
        with patch.object(asr, "decode", return_value=["one", "two"]) as decode:
            self.assertEqual(asr.transcribe("second.wav"), "two")
            self.assertEqual(asr.transcribe("first.wav"), "one")
            self.assertEqual(len(decode.call_args.args[0]), 2)
            decode.assert_called_once()
            asr.begin_sample(["first.wav", "second.wav"])
            asr.transcribe("first.wav")
            self.assertEqual(decode.call_count, 2)
            with self.assertRaisesRegex(ValueError, "outside"):
                asr.transcribe("other.wav")

    def test_empty_batch_has_no_gold_or_previous_sample_fallback(self):
        asr = BatchedASR.__new__(BatchedASR)
        asr.begin_sample(["one.wav"])
        with (
            patch.object(asr, "decode", return_value=[""]),
            self.assertRaises(ValueError),
        ):
            asr.transcribe("one.wav")

    def test_controller_reserves_three_seconds_and_forbids_hidden_asr_state(self):
        config = entry.configuration({"fewshot_token_budget": 0})
        self.assertEqual(config["timeout"], 30)
        self.assertEqual(config["soft_deadline_seconds"], 27)
        with self.assertRaises(ValueError):
            entry.configuration(
                {"fewshot_token_budget": 0, "asr_context_from_env": True}
            )

    def fixture(self, root, nested):
        folder = root / "input" / "public_test" if nested else root / "input"
        (folder / "zaic_tools").mkdir(parents=True)
        (folder / "zaic_tools/__init__.py").write_text("# runtime fixture")
        (folder / "public_test_tools_catalog.json").write_text("{}")
        (folder / "audio").mkdir()
        rows = []
        for index in range(4):
            audio = f"audio/{index}.wav"
            (folder / audio).write_bytes(b"fixture")
            rows.append(
                {"id": f"public_{index}", "context": {}, "history": [], "audio": audio}
            )
        (folder / "public_test.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in rows)
        )
        return root / "input"

    def test_official_flat_and_nested_structure_smoke_and_limit(self):
        for nested in (False, True):
            with self.subTest(nested=nested), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                data = self.fixture(root, nested)
                with patch.object(entry, "verify_release", return_value={}):
                    result = entry.run(
                        root, data, root / "result.jsonl", structure_only=True, limit=2
                    )
                self.assertEqual(result["samples"], 2)
                self.assertFalse(result["model_loaded"])
                self.assertFalse((root / "result.jsonl").exists())

    def test_cpu_override_requires_explicit_three_sample_diagnostic(self):
        with self.assertRaises(ValueError):
            entry.run(".", ".", "result.jsonl", cpu_smoke=True)
        with self.assertRaises(ValueError):
            entry.run(".", ".", "result.jsonl", cpu_smoke=True, limit=634)


if __name__ == "__main__":
    unittest.main()
