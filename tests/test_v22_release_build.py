import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_release_build import prepare, selection
from v22_release_selected_asr import digest


class BuildSelectionTests(unittest.TestCase):
    def config(self):
        model = {
            "name": "W-PM",
            "kind": "whisper",
            "revision": "revision",
            "licence": "BSD-3-Clause",
            "release_date": "2023-10-01",
            "parameters_conservative": 763857920,
            "files_sha256": {"config.json": "a" * 64, "model.safetensors": "b" * 64},
        }
        return {
            "source_context": "source",
            "qualified_context": "source",
            "llm_checkpoint": "C2-c1178",
            "checkpoint_spec_sha256": "c" * 64,
            "models": {
                "asr": model,
                "llm": {
                    **model,
                    "name": "Qwen/Qwen3-4B-Instruct-2507",
                    "parameters_conservative": 4411424256,
                },
            },
        }

    def source(self, root, config):
        source = root / "source"
        source.mkdir()
        (source / "predict.sh").write_text("# fixture\n")
        (source / "runtime-requirements.txt").write_text("transformers==5.13.0\n")
        (source / "Dockerfile").write_text(
            "FROM fixture\nCOPY training_code/ training_code/\nCOPY qualification/ qualification/\n"
        )
        release = {
            "status": "sealed",
            "controller": {"controller": "native", "fewshot_token_budget": 0},
            "models": config["models"],
            "checkpoint_spec_sha256": config["checkpoint_spec_sha256"],
            "training_reproduction": {"old": True},
            "qualification": {"old": True},
            "qualification_ids_sha256": "old",
            "source_sha256": {"predict.sh": digest(source / "predict.sh")},
        }
        (source / "release.json").write_text(json.dumps(release))
        return source

    def test_swap_is_only_a_selection_change_and_cannot_reuse_seal(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = self.config()
            source = self.source(root, config)
            original = (source / "release.json").read_bytes()
            config["models"]["asr"]["name"] = "W-PL"
            config["models"]["asr"]["parameters_conservative"] = 1540000000
            result = prepare(config, root, root / "dry", dry_run=True)
            self.assertFalse(result["weights_included"])
            release = json.loads((root / "dry/context/release.json").read_text())
            self.assertEqual(release["models"]["asr"]["name"], "W-PL")
            self.assertEqual(release["status"], "source-only")
            self.assertNotIn("qualification", release)
            self.assertEqual((source / "release.json").read_bytes(), original)
            with self.assertRaisesRegex(ValueError, "differs"):
                prepare(config, root, root / "production", dry_run=False)
            self.assertFalse((root / "production").exists())

    def test_solution1_and_existing_output_are_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = self.config()
            for output in [
                root / "outputs/release/v22-solution1",
                root / "outputs/release/v22-solution1/new",
            ]:
                with self.assertRaisesRegex(ValueError, "immutable"):
                    prepare(config, root, output, dry_run=True)
            with self.assertRaisesRegex(ValueError, "existing"):
                prepare(config, root, root, dry_run=True)

    def test_parameter_budget_and_model_pin_validation(self):
        original = self.config()
        self.assertEqual(selection(original)["llm_checkpoint"], "C2-c1178")
        for mutation in [
            {"parameters_conservative": 1600000000},
            {
                "files_sha256": {
                    "config.json": "a" * 64,
                    "../model.safetensors": "b" * 64,
                }
            },
            {"files_sha256": {"config.json": "invalid", "model.safetensors": "b" * 64}},
        ]:
            config = copy.deepcopy(original)
            config["models"]["asr"].update(mutation)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                selection(config)


if __name__ == "__main__":
    unittest.main()
