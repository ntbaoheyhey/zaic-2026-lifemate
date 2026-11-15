"""Exercise config selection through verification and both public entrypaths."""

import copy
import hashlib
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import v22_release_entrypoint as entry
from test_grounding_controller import FixtureEnv, tool
from v22_release_model import ReleaseSample
from v26_release_config import CONFIG_PATH, FLAGS, configuration


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ConfiguredReleaseEntrypointTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.directory = self.root / "release"
        self.directory.mkdir()
        self.script = self.directory / "package/scripts/v22_release_entrypoint.py"
        self.script.parent.mkdir(parents=True)
        self.script.write_text("# pinned source fixture\n")
        self.release = {
            "format": "v22-offline", "status": "qualification",
            "base_model": entry.BASE, "watchdog_seconds": 30,
            "internal_seconds": 27, "context_limit": 16384,
            "controller": {"fewshot_token_budget": 0, "block_repeated_calls": True},
            "controller_config": CONFIG_PATH, "packages": {}, "models": {},
            "source_sha256": {
                "package/scripts/v22_release_entrypoint.py": digest(self.script),
            },
        }
        self.weights = {"llm": "weights/selected-llm", "asr": "weights/frozen-asr"}
        for name, relative in self.weights.items():
            folder = self.directory / relative
            folder.mkdir(parents=True)
            header = json.dumps({"fixture": {
                "dtype": "F16", "shape": [2], "data_offsets": [0, 4],
            }}).encode()
            weight = folder / "model.safetensors"
            weight.write_bytes(struct.pack("<Q", len(header)) + header + b"\0" * 4)
            self.release["models"][name] = {
                "files_sha256": {weight.name: digest(weight)},
                "parameters_conservative": 2, "revision": "fixture-revision",
                "licence": "fixture-licence", "release_date": "2025-01-01",
                "kind": "whisper" if name == "asr" else "qwen",
            }
        self.bind(dict.fromkeys(FLAGS, False))

    def bind(self, flags, *, max_recovery_calls=3):
        path = self.directory / CONFIG_PATH
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(configuration(
            flags, self.weights, max_recovery_calls=max_recovery_calls,
        )))
        self.release["source_sha256"][CONFIG_PATH] = digest(path)
        (self.directory / "release.json").write_text(json.dumps(self.release))

    def test_selected_weights_are_verified_and_old_default_paths_are_not_used(self):
        with patch.object(entry, "__file__", str(self.script)):
            verified = entry.verify_release(self.directory, qualification_only=True)
            self.assertEqual(verified, self.release)
            # Matching files in the old location cannot mask corruption of the
            # config-selected model, which is the one inference will load.
            for name, relative in self.weights.items():
                old = self.directory / "package/models" / name
                old.mkdir(parents=True)
                (old / "model.safetensors").write_bytes(
                    (self.directory / relative / "model.safetensors").read_bytes()
                )
            selected = self.directory / self.weights["llm"] / "model.safetensors"
            selected.write_bytes(selected.read_bytes()[:-1] + b"x")
            with self.assertRaises(ValueError):
                entry.verify_release(self.directory, qualification_only=True)

    def test_cli_and_notebook_share_flags_paths_and_production_deadlines(self):
        for enabled in (False, True):
            flags = dict.fromkeys(FLAGS, enabled)
            self.bind(flags, max_recovery_calls=1)
            # A stale inline duplicate cannot override the config file.
            self.release["controller"].update(dict.fromkeys(FLAGS, not enabled))
            (self.directory / "release.json").write_text(json.dumps(self.release))
            layout = {"split": "public_test", "input": self.root / "input.jsonl"}
            layout["input"].write_text("")
            with (
                self.subTest(enabled=enabled),
                patch.object(entry, "__file__", str(self.script)),
                patch("v21_offline_guard.install"),
                patch.object(entry, "input_layout", return_value=layout),
                patch.object(entry, "runtime_root", return_value=self.root / "data"),
                patch.object(entry, "load_runtime"),
                patch.object(entry, "ReleaseWatchdog") as watchdog,
                patch.object(entry.ReleaseSession, "predict", return_value={"stub": True}),
            ):
                options = {"qualification_only": True}
                notebook = entry.prepare_session(
                    self.directory, self.root / "data", self.root / "notebook.jsonl",
                    **options,
                )
                notebook_settings = copy.deepcopy(watchdog.call_args.args[1])
                self.assertEqual(entry.run(
                    self.directory, self.root / "data", self.root / "cli.jsonl", **options,
                ), {"stub": True})
                self.assertEqual(watchdog.call_args.args[1], notebook_settings)
                config = notebook_settings["config"]
                self.assertEqual({key: config[key] for key in FLAGS}, flags)
                self.assertEqual(config["max_recovery_calls"], 1)
                self.assertEqual((config["timeout"], config["soft_deadline_seconds"]), (30, 27))
                self.assertTrue(config["block_repeated_calls"])
                self.assertEqual(config["context_limit"], 16384)
                self.assertEqual(notebook_settings["model"], str(
                    self.directory / self.weights["llm"]))
                self.assertEqual(notebook_settings["asr_model"], str(
                    self.directory / self.weights["asr"]))
                self.assertEqual(notebook.metadata["controller_config_sha256"],
                                 self.release["source_sha256"][CONFIG_PATH])

    def test_config_tampering_prevents_any_worker_start(self):
        path = self.directory / CONFIG_PATH
        changed = json.loads(path.read_text())
        changed["flags"]["recover_empty_search"] = True
        path.write_text(json.dumps(changed))
        with (
            patch.object(entry, "__file__", str(self.script)),
            patch("v21_offline_guard.install"),
            patch.object(entry, "ReleaseWatchdog") as watchdog,
            self.assertRaises(ValueError),
        ):
            entry.run(self.directory, self.root / "data", self.root / "out.jsonl",
                      qualification_only=True)
        watchdog.assert_not_called()

    def test_config_controls_recovery_in_real_release_pipeline(self):
        catalog = {"fixture.search": tool(
            "fixture.search", {"query": {"type": "string"}},
        )}
        split = self.root / "public_test"
        split.mkdir()
        (split / "public_test_tools_catalog.json").write_text(json.dumps({
            "apps": [{"tools": list(catalog.values())}],
        }))
        row = {
            "id": "synthetic-recovery", "audio": "audio/request.wav", "history": [],
            "context": {"installed_apps": {"fixture": {"tools": list(catalog)}}},
        }
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                flags = dict.fromkeys(FLAGS, False)
                flags["recover_empty_search"] = enabled
                self.bind(flags, max_recovery_calls=1)
                selected = entry.release_selection(self.directory, self.release)
                replies = iter(['<tool_call>' + json.dumps({
                    "name": "fixture.search",
                    "arguments": {"query": "violet emerald amber"},
                }) + '</tool_call>', "Finished"])
                sample = ReleaseSample({
                    "root": str(self.root), "split": "public_test",
                    "config": selected["controller"],
                }, asr=lambda paths: ["synthetic request" for _ in paths],
                    llm=lambda *args, replies=replies, **kwargs: next(replies))
                env = FixtureEnv(catalog, lambda *_: {"ok": True, "items": []})
                sample.sample_environment = lambda *_, env=env: env
                result = sample(row, lambda *_: None)
                calls = result["prediction"]["tool_calls"]
                self.assertEqual(calls, env.get_tool_calls())
                self.assertEqual(len(calls), 2 if enabled else 1, result["trace"])
                self.assertEqual(calls[0]["arguments"]["query"], "violet emerald amber")
                if enabled:
                    self.assertEqual(calls[1]["arguments"]["query"], "violet emerald")
                self.assertFalse(result["trace"]["execution_error"])

    def test_legacy_selection_keeps_the_exact_s1_controller_and_paths(self):
        release = copy.deepcopy(self.release)
        del release["controller_config"]
        original = copy.deepcopy(release)
        selected = entry.release_selection(self.directory, release)
        self.assertEqual(selected["controller"], entry.configuration(release["controller"]))
        self.assertEqual(selected["weights"], {
            name: self.directory / "package/models" / name for name in ("llm", "asr")
        })
        self.assertNotIn("config_sha256", selected)
        self.assertEqual(release, original)


if __name__ == "__main__":
    unittest.main()
