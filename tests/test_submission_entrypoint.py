import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cuda_audio import CudaAudioSample
from submission_entrypoint import (
    digest,
    input_layout,
    main,
    runtime_config,
    runtime_root,
    validate_predictions,
    verify_execution_sources,
    verify_package,
)
from test_submission_runtime import SyntheticEnv


def input_fixture(folder, split):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{split}.jsonl").write_text('{"id":"synthetic"}\n')
    (folder / f"{split}_tools_catalog.json").write_text('{"apps":[]}')
    (folder / "zaic_tools").mkdir()
    (folder / "zaic_tools/__init__.py").write_text("# synthetic runtime\n")
    state = folder / f"{split}_environment/synthetic/state.json"
    state.parent.mkdir(parents=True)
    state.write_text('{"hidden":true}')


class SubmissionEntrypointTests(unittest.TestCase):
    def test_diagnostic_limit_is_rejected_for_test_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_fixture(root / "provided", "private_test")
            args = [
                "entry",
                "--package",
                "unused",
                "--input",
                str(root / "provided"),
                "--output",
                str(root / "result/submission.jsonl"),
                "--dev-a-limit",
                "20",
            ]
            with (
                patch.object(sys, "argv", args),
                self.assertRaisesRegex(ValueError, "audited dev-A"),
            ):
                main()

    def test_host_source_must_match_the_frozen_package_before_inference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            scripts = root / "scripts"
            source.mkdir()
            scripts.mkdir()
            code = source / "pipeline.py"
            runner = scripts / "submission_entrypoint.py"
            code.write_text("# original\n")
            runner.write_text("# runner\n")
            package = {
                "files_sha256": {
                    "src/lifemate/pipeline.py": digest(code),
                    "scripts/submission_entrypoint.py": digest(runner),
                }
            }
            verify_execution_sources(package, source, scripts)
            code.write_text("# different checkout\n")
            with self.assertRaisesRegex(ValueError, "Execution source differs"):
                verify_execution_sources(package, source, scripts)

    def test_flat_alias_preserves_input_and_never_opens_environment_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "provided"
            input_fixture(data, "private_test")
            original_open = Path.open

            def guarded_open(path, *args, **kwargs):
                if any(x.endswith("_environment") for x in path.parts):
                    raise AssertionError("Only ToolEnv may open environment files")
                return original_open(path, *args, **kwargs)

            with patch.object(Path, "open", guarded_open):
                layout = input_layout(data)
                alias_root = runtime_root(layout, root / "work")
                self.assertEqual(runtime_root(layout, root / "work"), alias_root)
            self.assertTrue((alias_root / "private_test").is_symlink())
            self.assertEqual((alias_root / "private_test").resolve(), data.resolve())
            self.assertEqual(layout["split"], "private_test")
            with self.assertRaises(ValueError):
                runtime_root(layout, data / "must-not-write")

    def test_nested_layout_and_ambiguity_are_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_fixture(root / "public_test", "public_test")
            layout = input_layout(root)
            self.assertFalse(layout["flat"])
            self.assertEqual(runtime_root(layout, root / "unused"), root.resolve())
            input_fixture(root / "private_test", "private_test")
            with self.assertRaises(ValueError):
                input_layout(root)
            self.assertEqual(
                input_layout(root, "private_test")["split"], "private_test"
            )

    def test_existing_alias_cannot_be_retargeted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_fixture(root / "provided", "private_test")
            layout = input_layout(root / "provided")
            alias_root = runtime_root(layout, root / "work")
            alias = alias_root / "private_test"
            alias.unlink()
            alias.symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                runtime_root(layout, root / "work")

    def test_output_cannot_be_written_inside_supplied_nested_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_fixture(root / "private_test", "private_test")
            args = [
                "entry",
                "--package",
                "unused",
                "--input",
                str(root),
                "--output",
                str(root / "result/submission.jsonl"),
            ]
            with (
                patch.object(sys, "argv", args),
                self.assertRaisesRegex(ValueError, "supplied input"),
            ):
                main()
            self.assertFalse((root / "result").exists())

    def test_runtime_configuration_rejects_unpackaged_flags_and_unsafe_limits(self):
        self.assertEqual(runtime_config({"fewshot_token_budget": 0})["fewshot_token_budget"], 0)
        self.assertTrue(
            runtime_config({"block_repeated_calls": True})["block_repeated_calls"]
        )
        for bad in [
            {"fewshot_bank": "unpackaged-bank"},
            {"timeout": 31},
            {"context_limit": 16385},
            {"max_tokens": 16384},
            {"fewshot_token_budget": -1},
            {"fewshot_token_budget": 0.5},
            {"fewshot_token_budget": False},
            {"block_repeated_calls": "true"},
            {"soft_stop_seconds": float("nan")},
            {"controller": "baseline", "block_repeated_calls": True},
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                runtime_config(bad)

    def test_predictions_keep_all_calls_and_never_invent_an_unknown_hash(self):
        prediction = {
            "id": "synthetic",
            "tool_calls": [{"name": "synthetic.write", "arguments": {"value": 1}}],
            "state_hash": "recorded",
        }
        trace = {"id": "synthetic", "executed_call_count": 1}
        self.assertEqual(
            validate_predictions([prediction], [trace], ["synthetic"])[
                "unknown_state_hashes"
            ],
            0,
        )
        with self.assertRaises(ValueError):
            validate_predictions(
                [{**prediction, "tool_calls": []}], [trace], ["synthetic"]
            )
        prediction["state_hash"] = None
        with self.assertRaises(ValueError):
            validate_predictions([prediction], [trace], ["synthetic"])
        trace["timed_out"] = True
        self.assertEqual(
            validate_predictions([prediction], [trace], ["synthetic"])[
                "unknown_state_hashes"
            ],
            1,
        )
        self.assertIsNone(prediction["state_hash"])

    def test_package_tampering_and_input_environment_payloads_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            code = root / "runtime.py"
            code.write_text("# pinned source\n")
            registry = {
                "qwen3.5-4b": {
                    "base_model": "fixture/llm",
                    "base_revision": "a" * 40,
                    "base_parameter_count": 100,
                },
                "qwen3-asr": {
                    "base_model": "fixture/asr",
                    "base_revision": "b" * 40,
                    "base_parameter_count": 20,
                },
            }
            (root / "configs").mkdir()
            registry_path = root / "configs/models.json"
            registry_path.write_text(json.dumps(registry))
            package = {
                "config": {},
                "model_key": "qwen3.5-4b",
                "model": {
                    "repo_id": "fixture/llm",
                    "revision": "a" * 40,
                    "base_parameter_count": 100,
                },
                "asr": {
                    "repo_id": "fixture/asr",
                    "revision": "b" * 40,
                    "base_parameter_count": 20,
                },
                "files_sha256": {
                    "runtime.py": digest(code),
                    "configs/models.json": digest(registry_path),
                },
            }
            manifest = root / "package.json"
            manifest.write_text(json.dumps(package))
            verify_package(root)
            code.write_text("# changed\n")
            with self.assertRaises(ValueError):
                verify_package(root)
            package["files_sha256"]["runtime.py"] = digest(code)
            path = root / "private_test_environment/synthetic/state.json"
            path.parent.mkdir(parents=True)
            path.write_text("{}")
            package["files_sha256"][str(path.relative_to(root))] = "not-opened"
            manifest.write_text(json.dumps(package))
            with self.assertRaisesRegex(ValueError, "outside"):
                verify_package(root)

    def test_flat_private_audio_uses_correct_split_and_one_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "provided"
            input_fixture(data, "private_test")
            audio = data / "audio/synthetic.wav"
            audio.parent.mkdir()
            audio.write_bytes(b"synthetic")
            layout = input_layout(data)
            alias_root = runtime_root(layout, root / "work")
            sample = CudaAudioSample.__new__(CudaAudioSample)
            sample.root, sample.split = alias_root, "private_test"
            sample.config = {
                "controller": "native",
                "context_limit": 100,
                "max_tokens": 10,
                "timeout": 30,
            }
            sample.catalog = {}
            sample.reset_memory_peak = Mock()
            sample.tensor_count, sample.asr_count = 100, 20
            sample.runtime = SimpleNamespace(ToolEnv=Mock(return_value=SyntheticEnv()))
            sample.asr = SimpleNamespace(
                transcribe=Mock(return_value="Nội dung tổng hợp")
            )
            sample.backend = SimpleNamespace(
                complete=Mock(return_value="Đã xong"), last_finish_reason="stop"
            )
            row = {
                "id": "synthetic",
                "audio": "audio/synthetic.wav",
                "history": [],
                "context": {"installed_apps": {}},
            }
            result = sample(row, lambda event: None)
            sample.runtime.ToolEnv.assert_called_once_with(
                "private_test", "synthetic", root=alias_root
            )
            self.assertEqual(
                sample.asr.transcribe.call_args.args[0].resolve(), audio.resolve()
            )
            self.assertFalse(result["trace"]["execution_error"])
            self.assertEqual(result["prediction"]["tool_calls"], [])


if __name__ == "__main__":
    unittest.main()
