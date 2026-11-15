"""Real tiny tensor fixtures for config-driven source/weight rebinding."""

import copy
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v24_release_worker import digest, qualification_release
from v26_release_config import CONFIG_PATH, FLAGS, configuration, runtime_selection
from v26_release_weights import bind_export, materialize


class ConfiguredWeightReuseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.source, self.export = self.root / "source", self.root / "export"
        self.source.mkdir()
        self.export.mkdir()
        script = self.source / "package/scripts/fixture.py"
        script.parent.mkdir(parents=True)
        script.write_text("# Invented new controller source\n")
        self.config = configuration(dict.fromkeys(FLAGS, True),
                                    {"llm": "weights/selected", "asr": "weights/frozen"},
                                    max_recovery_calls=1)
        path = self.source / CONFIG_PATH
        path.parent.mkdir()
        path.write_text(json.dumps(self.config))
        self.current = {
            "format": "v22-offline", "status": "source-only", "source_commit": "new",
            "base_model": "fixture-base", "checkpoint_spec_sha256": "1" * 64,
            "reference_public_sha256": "2" * 64,
            "qualification_panel": {"count": 634, "id_digest": "fixture-panel"},
            "packages": {"torch": "2.11.0"}, "tooling_packages": {"fixture": "1"},
            "watchdog_seconds": 30, "internal_seconds": 27, "context_limit": 16384,
            "controller": {"timeout": 30}, "controller_config": CONFIG_PATH,
            "source_sha256": {name: digest(self.source / name) for name in (
                "package/scripts/fixture.py", CONFIG_PATH,
            )},
        }
        self.prior = copy.deepcopy(self.current)
        self.prior.pop("controller_config")
        self.prior.update(status="qualification", source_commit="old",
                          reference_public_sha256="3" * 64, controller={"old": True},
                          qualification={"status": "PASS_OLD_SOURCE_ONLY"}, models={})
        for name in ("llm", "asr"):
            folder = self.export / "package/models" / name
            folder.mkdir(parents=True)
            header = json.dumps({"fixture": {
                "dtype": "F16", "shape": [2], "data_offsets": [0, 4],
            }}).encode()
            tensor = folder / "model.safetensors"
            tensor.write_bytes(struct.pack("<Q", len(header)) + header + b"\0" * 4)
            self.prior["models"][name] = {
                "parameters_conservative": 2,
                "files_sha256": {tensor.name: digest(tensor)},
                "files_bytes": {tensor.name: tensor.stat().st_size},
            }
        (self.export / "release.json").write_text(json.dumps(self.prior))
        self.pin = digest(self.export / "release.json")
        (self.source / "release.json").write_text(json.dumps(self.current))
        counts = patch("v26_release_weights.COUNTS", {"llm": 2, "asr": 2})
        counts.start()
        self.addCleanup(counts.stop)

    def snapshot(self, folder):
        return {str(p.relative_to(folder)): p.read_bytes()
                for p in folder.rglob("*") if p.is_file()}

    def bind(self):
        bound = bind_export(self.current, self.prior, self.pin)
        # Preserve even noncanonical JSON bytes across the remote copy.
        (self.source / "release.json").write_text(json.dumps(bound, sort_keys=True))
        return {
            "policy": "v26-B", "source_commit": "new",
            "qualified_release_sha256": digest(self.source / "release.json"),
            "reused_model_release_sha256": self.pin,
        }

    def test_fresh_source_gets_selected_weights_and_no_old_parity_or_unpinned_files(self):
        (self.source / "unrelated.txt").write_text("do not transport")
        before_source, before_export = self.snapshot(self.source), self.snapshot(self.export)
        output = materialize(self.source, self.export, self.root / "result", self.pin)
        result = json.loads((output / "release.json").read_text())
        self.assertEqual(result["source_commit"], "new")
        self.assertEqual(result["reference_public_sha256"], "2" * 64)
        self.assertEqual(result["controller"], self.current["controller"])
        self.assertEqual(result["weights_export_sha256"], self.pin)
        self.assertNotIn("qualification", result)
        self.assertFalse((output / "unrelated.txt").exists())
        self.assertFalse((output / "package/models").exists())
        selected = runtime_selection(output, result)
        self.assertEqual(selected["controller"]["max_recovery_calls"], 1)
        for name, path in selected["weights"].items():
            self.assertEqual(path, output / self.config["weights"][name])
            self.assertEqual(digest(path / "model.safetensors"),
                             self.prior["models"][name]["files_sha256"]["model.safetensors"])
        self.assertEqual(self.snapshot(self.source), before_source)
        self.assertEqual(self.snapshot(self.export), before_export)

    def test_registered_worker_preserves_exact_bound_manifest_bytes(self):
        plan = self.bind()
        output = qualification_release(plan, self.export, self.source, self.root / "temp")
        self.assertEqual(digest(output / "release.json"), plan["qualified_release_sha256"])
        self.assertTrue((output / "weights/selected/model.safetensors").is_file())
        self.assertFalse((self.source / "weights").exists())
        # Legacy reuse remains strict about changes in controller/reference.
        plan.pop("policy")
        with self.assertRaisesRegex(ValueError, "inference contract"):
            qualification_release(plan, self.export, self.source, self.root / "legacy")

    def test_changed_checkpoint_runtime_or_panel_cannot_bind(self):
        for key, value in (("checkpoint_spec_sha256", "4" * 64), ("base_model", "other"),
                           ("packages", {}), ("qualification_panel", {}),
                           ("watchdog_seconds", 50)):
            changed = copy.deepcopy(self.current)
            changed[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "checkpoint"):
                bind_export(changed, self.prior, self.pin)

    def test_changed_model_binding_or_export_pin_fails_before_output(self):
        self.bind()
        path = self.source / "release.json"
        bound = json.loads(path.read_text())
        bound["models"]["llm"]["parameters_conservative"] = 1
        path.write_text(json.dumps(bound))
        with self.assertRaisesRegex(ValueError, "model binding"):
            materialize(self.source, self.export, self.root / "changed", self.pin)
        with self.assertRaisesRegex(ValueError, "registered pin"):
            materialize(self.source, self.export, self.root / "wrong-pin", "0" * 64)
        self.assertFalse((self.root / "changed").exists())
        self.assertFalse((self.root / "wrong-pin").exists())

    def test_changed_config_or_tensor_fails_before_output(self):
        config = self.source / CONFIG_PATH
        original = config.read_bytes()
        config.write_bytes(original + b" ")
        with self.assertRaisesRegex(ValueError, "config changed"):
            materialize(self.source, self.export, self.root / "config-changed", self.pin)
        config.write_bytes(original)
        tensor = self.export / "package/models/llm/model.safetensors"
        tensor.write_bytes(tensor.read_bytes()[:-1] + b"x")
        with self.assertRaises(ValueError):
            materialize(self.source, self.export, self.root / "tensor-changed", self.pin)
        self.assertFalse((self.root / "config-changed").exists())
        self.assertFalse((self.root / "tensor-changed").exists())

    def test_sealed_source_or_export_and_existing_output_are_preserved(self):
        for target in ("source", "export"):
            source, exported = copy.deepcopy(self.current), copy.deepcopy(self.prior)
            (source if target == "source" else exported)["status"] = "sealed"
            with self.subTest(target=target), self.assertRaises(ValueError):
                bind_export(source, exported, self.pin)
        before = self.snapshot(self.source)
        for output in (self.source, self.source / "nested", self.export / "nested"):
            with self.subTest(output=output), self.assertRaisesRegex(ValueError, "overwrite"):
                materialize(self.source, self.export, output, self.pin)
        self.assertEqual(self.snapshot(self.source), before)

    def test_source_weight_alias_cannot_silently_break_configured_paths(self):
        (self.source / "alternate").mkdir()
        (self.source / "weights").symlink_to("alternate", target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlinks"):
            materialize(self.source, self.export, self.root / "aliased", self.pin)
        self.assertFalse((self.root / "aliased").exists())


if __name__ == "__main__":
    unittest.main()
