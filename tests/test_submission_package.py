import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_submission_package import best_config, copy_checkpoint


class SubmissionPackageTests(unittest.TestCase):
    def test_working_best_flags_are_preserved_and_unknown_flags_fail_closed(self):
        config = best_config(
            {"controller": "native", "flags": ["--block-repeated-calls"]}
        )
        self.assertTrue(config["block_repeated_calls"])
        self.assertFalse(config["normalize_arguments"])
        self.assertEqual(config["timeout"], 30)
        with self.assertRaises(ValueError):
            best_config(
                {"controller": "native", "flags": ["--fewshot-bank", "unpackaged"]}
            )

    def test_checkpoint_copy_excludes_cache_and_unrelated_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / "source", Path(tmp) / "target"
            source.mkdir()
            (source / "config.json").write_text("{}")
            (source / "model.safetensors").write_bytes(b"synthetic weights")
            (source / "auth.json").write_text(json.dumps({"private": "not packaged"}))
            (source / ".cache").mkdir()
            (source / ".cache/private").write_text("not packaged")
            copy_checkpoint(source, target)
            self.assertEqual(
                {p.name for p in target.iterdir()}, {"config.json", "model.safetensors"}
            )
            (target / "config.json").write_text('{"changed":true}')
            self.assertEqual((source / "config.json").read_text(), "{}")


if __name__ == "__main__":
    unittest.main()
