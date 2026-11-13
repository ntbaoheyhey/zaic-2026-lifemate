import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import v22_release_entrypoint as entrypoint
from v22_release_reproduction import FORMAT, attach, digest, validate, verify


class TrainingReproductionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.release = self.root / "release"
        self.release.mkdir()
        self.snapshot = self.root / "snapshot"
        pins = {"model.safetensors": "a" * 64}
        self.record = {
            "status": "qualification",
            "models": {name: {"files_sha256": pins} for name in ("llm", "asr")},
            "source_sha256": {},
            "training_reproduction": "pending-frozen-selection",
        }
        self.manifest = {
            "format": FORMAT,
            "training_data_policy": "train-only",
            "inference_files_sha256": {name: pins for name in ("llm", "asr")},
            "stages": [],
        }
        for component in ("llm", "asr"):
            folder = self.snapshot / "stages" / component
            folder.mkdir(parents=True)
            source = folder / "train.py"
            source.write_text("print('original training snapshot')\n")
            self.manifest["stages"].append(
                {
                    "id": component,
                    "component": component,
                    "description": "Reproduce the selected " + component + " model.",
                    "seed": 2026,
                    "depends_on": [],
                    "source_files_sha256": {"train.py": digest(source)},
                    "output_files_sha256": pins,
                    "commands": [
                        ["python", "train.py", "--input", "input with spaces"]
                    ],
                    "environment": {"PYTHONHASHSEED": "2026"},
                    "resources": [
                        {
                            "url": "https://example.com/training/v1",
                            "revision": "v1",
                            "instructions": "Place the verified train-only input in the stage directory.",
                            "files_sha256": {"train.jsonl": "b" * 64},
                        }
                    ],
                }
            )
        (self.release / "release.json").write_text(json.dumps(self.record))

    def test_freezes_original_training_snapshots_with_exact_portable_commands(self):
        newer = self.release / "package" / "train.py"
        newer.parent.mkdir()
        newer.write_text("print('newer inference version')\n")
        result = attach(self.release, self.snapshot, self.manifest)
        release = json.loads((self.release / "release.json").read_text())
        self.assertEqual(result["stages"], ["llm", "asr"])
        self.assertEqual(verify(self.release, release), self.manifest)
        original = self.release / "training_code/stages/llm/train.py"
        self.assertEqual(original.read_text(), "print('original training snapshot')\n")
        self.assertNotEqual(original.read_bytes(), newer.read_bytes())
        readme = (self.release / "training_code/README.md").read_text()
        self.assertIn("python train.py --input 'input with spaces'", readme)
        self.assertIn("export PYTHONHASHSEED=2026", readme)
        self.assertIn("https://example.com/training/v1", readme)
        self.assertFalse(list(self.release.rglob("*.safetensors")))

    def test_changed_snapshot_rejected_before_release_is_modified(self):
        path = self.snapshot / "stages/llm/train.py"
        path.write_text("print('unrecorded edit')\n")
        before = (self.release / "release.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "differs"):
            attach(self.release, self.snapshot, self.manifest)
        self.assertEqual(before, (self.release / "release.json").read_bytes())
        self.assertFalse((self.release / "training_code").exists())

    def test_replay_setup_and_unrecorded_environment_are_visible_before_commands(self):
        stage = self.manifest["stages"][0]
        stage.update(
            setup_instructions="Mount the preceding checkpoint beside this stage.",
            working_directory_requirement="Replay the notebook in /kaggle/working.",
            environment_limit="The original export pip-freeze was not retained.",
        )
        attach(self.release, self.snapshot, self.manifest)
        readme = (self.release / "training_code/README.md").read_text()
        command_position = readme.index("python train.py")
        for field in (
            "setup_instructions",
            "working_directory_requirement",
            "environment_limit",
        ):
            self.assertLess(readme.index(stage[field]), command_position)

    def test_training_chain_and_model_identity_cannot_be_substituted(self):
        changed = copy.deepcopy(self.manifest)
        changed["inference_files_sha256"]["llm"] = {"model.safetensors": "c" * 64}
        with self.assertRaisesRegex(ValueError, "inference model"):
            validate(changed, self.record)
        changed = copy.deepcopy(self.manifest)
        changed["stages"][0]["depends_on"] = ["asr"]
        with self.assertRaisesRegex(ValueError, "precede"):
            validate(changed, self.record)

    def test_verify_detects_changed_source_and_missing_release_pin(self):
        attach(self.release, self.snapshot, self.manifest)
        release = json.loads((self.release / "release.json").read_text())
        name = "training_code/stages/llm/train.py"
        changed = copy.deepcopy(release)
        del changed["source_sha256"][name]
        with self.assertRaisesRegex(ValueError, "file pins"):
            verify(self.release, changed)
        (self.release / name).write_text("print('changed after sealing')\n")
        with self.assertRaisesRegex(ValueError, "source changed"):
            verify(self.release, release)

    def test_frozen_sources_and_sealed_release_cannot_be_overwritten(self):
        attach(self.release, self.snapshot, self.manifest)
        with self.assertRaisesRegex(ValueError, "replace frozen"):
            attach(self.release, self.snapshot, self.manifest)
        self.record["status"] = "sealed"
        (self.release / "release.json").write_text(json.dumps(self.record))
        with self.assertRaisesRegex(ValueError, "sealed"):
            attach(self.release, self.snapshot, self.manifest)

    def test_real_entrypoint_requires_reproduction_only_for_sealed_release(self):
        record = copy.deepcopy(self.record)
        record.update(
            format="v22-offline",
            base_model=entrypoint.BASE,
            watchdog_seconds=30,
            internal_seconds=27,
            context_limit=16384,
            controller={},
        )
        for model in record["models"].values():
            model.update(
                parameters_conservative=1,
                revision="v1",
                licence="Apache-2.0",
                release_date="2025-01-01",
                kind="qwen",
            )
        headers = ({"weight": {"shape": [1], "dtype": "F16"}}, {})
        with (
            patch.object(
                entrypoint,
                "__file__",
                str(self.release / "package/scripts/v22_release_entrypoint.py"),
            ),
            patch.object(entrypoint, "verify_files"),
            patch.object(entrypoint, "configuration"),
            patch.object(entrypoint, "read_headers", return_value=headers),
        ):
            (self.release / "release.json").write_text(json.dumps(record))
            self.assertEqual(
                entrypoint.verify_release(self.release, qualification_only=True)[
                    "status"
                ],
                "qualification",
            )
            record["status"] = "sealed"
            (self.release / "release.json").write_text(json.dumps(record))
            with self.assertRaisesRegex(ValueError, "reproduction is missing"):
                entrypoint.verify_release(self.release)

    def test_credentials_and_escaped_source_paths_are_not_packaged(self):
        for url in (
            "https://user:password@example.com/data",
            "https://example.com/data?token=private",
        ):
            changed = copy.deepcopy(self.manifest)
            changed["stages"][0]["resources"][0]["url"] = url
            with (
                self.subTest(url=url),
                self.assertRaisesRegex(ValueError, "credential-free"),
            ):
                validate(changed, self.record)
        changed = copy.deepcopy(self.manifest)
        changed["stages"][0]["source_files_sha256"] = {"../outside.py": "a" * 64}
        with self.assertRaisesRegex(ValueError, "relative paths"):
            validate(changed, self.record)


if __name__ == "__main__":
    unittest.main()
