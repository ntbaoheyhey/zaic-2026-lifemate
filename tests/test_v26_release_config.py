import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from v26_release_config import (
    CONFIG_PATH,
    FLAGS,
    configuration,
    read_config,
    runtime_selection,
)


class ControllerConfigTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / "release"
        self.root.mkdir()
        self.flags = dict.fromkeys(FLAGS, False)
        self.base = {
            "controller": "native", "timeout": 30, "soft_deadline_seconds": 27,
            "max_tokens": 256, "context_limit": 16384,
            "block_repeated_calls": True, "contact_ambiguity_guard": True,
            "partial_capability_prompt": True,
        }
        self.release = {"controller": self.base, "controller_config": CONFIG_PATH,
                        "source_sha256": {}}
        self.bind(configuration(self.flags))

    def bind(self, config):
        path = self.root / CONFIG_PATH
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(config))
        self.release["source_sha256"][CONFIG_PATH] = hashlib.sha256(path.read_bytes()).hexdigest()
        for relative in config.get("weights", {}).values():
            (self.root / relative).mkdir(parents=True, exist_ok=True)

    def test_off_flags_preserve_every_s1_option_and_manifest(self):
        original = copy.deepcopy(self.release)
        result = runtime_selection(self.root, self.release)
        self.assertEqual({key: result["controller"][key] for key in self.base}, self.base)
        self.assertEqual({key: result["controller"][key] for key in FLAGS}, self.flags)
        self.assertEqual(self.release, original)
        self.assertEqual(result["weights"]["llm"], self.root / "package/models/llm")

    def test_flags_change_only_through_rebound_config(self):
        before = runtime_selection(self.root, self.release)
        config = configuration({**self.flags, "date_table": True})
        (self.root / CONFIG_PATH).write_text(json.dumps(config))
        with self.assertRaisesRegex(ValueError, "changed after"):
            runtime_selection(self.root, self.release)
        self.bind(config)
        after = runtime_selection(self.root, self.release)
        self.assertTrue(after["controller"]["date_table"])
        self.assertEqual(before["weights"], after["weights"])
        self.assertNotEqual(before["config_sha256"], after["config_sha256"])

    def test_weight_swap_uses_config_for_both_model_paths(self):
        self.bind(configuration(self.flags, {"llm": "weights/challenger", "asr": "weights/frozen-asr"}))
        result = runtime_selection(self.root, self.release)
        self.assertEqual(result["weights"], {"llm": self.root / "weights/challenger",
                                            "asr": self.root / "weights/frozen-asr"})
        self.assertEqual({k: result["controller"][k] for k in self.base}, self.base)

    def test_recovery_budget_uses_d_schema_without_changing_watchdog(self):
        for enabled in (False, True):
            for budget in (1, 2, 3):
                with self.subTest(enabled=enabled, budget=budget):
                    self.bind(configuration(
                        {**self.flags, "recover_empty_search": enabled},
                        max_recovery_calls=budget,
                    ))
                    result = runtime_selection(self.root, self.release)
                    self.assertEqual(result["controller"]["max_recovery_calls"], budget)
                    self.assertEqual(result["controller"]["recover_empty_search"], enabled)
                    self.assertEqual({k: result["controller"][k] for k in self.base}, self.base)

    def test_recovery_budget_rejects_coercion_and_unbounded_values(self):
        for budget in (True, False, 0, -1, 4, 3.0, "3", None):
            with self.subTest(budget=budget), self.assertRaisesRegex(ValueError, "max_recovery_calls"):
                configuration(self.flags, max_recovery_calls=budget)

    def test_rebound_config_still_validates_recovery_budget(self):
        self.assertEqual(read_config(self.root, self.release)["max_recovery_calls"], 3)
        self.bind({**configuration(self.flags), "max_recovery_calls": 4})
        with self.assertRaisesRegex(ValueError, "max_recovery_calls"):
            runtime_selection(self.root, self.release)

    def test_unbound_missing_or_modified_config_is_rejected(self):
        for key in ("source_sha256", "controller_config"):
            invalid = copy.deepcopy(self.release)
            invalid.pop(key)
            with self.subTest(key=key), self.assertRaises(ValueError):
                read_config(self.root, invalid)
        (self.root / CONFIG_PATH).unlink()
        with self.assertRaises(FileNotFoundError):
            read_config(self.root, self.release)

    def test_flags_cannot_change_limits_or_accept_truthy_values(self):
        for flags in ({**self.flags, "timeout": 50}, {"date_table": False},
                      {**self.flags, "date_table": "false"},
                      {**self.flags, "date_table": 0}, [], None):
            with self.subTest(flags=flags), self.assertRaises(ValueError):
                configuration(flags)

    def test_invalid_paths_and_overlapping_models_are_rejected(self):
        for path in ("../outside", "/outside", ".", "", "a/../../outside", "a\\b", "C:/weights"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                configuration(self.flags, {"llm": path, "asr": "weights/asr"})
        for llm in ("weights/asr", "weights", "weights/asr/child"):
            with self.subTest(llm=llm), self.assertRaises(ValueError):
                configuration(self.flags, {"llm": llm, "asr": "weights/asr"})

    def test_symlinks_cannot_escape_or_alias_model_directories(self):
        outside = self.root.parent / "outside"
        outside.mkdir()
        (self.root / "escape").symlink_to(outside, target_is_directory=True)
        self.bind(configuration(self.flags, {"llm": "escape", "asr": "package/models/asr"}))
        with self.assertRaisesRegex(ValueError, "escape"):
            runtime_selection(self.root, self.release)
        (self.root / "alias").symlink_to(self.root / "package/models/asr", target_is_directory=True)
        self.bind(configuration(self.flags, {"llm": "alias", "asr": "package/models/asr"}))
        with self.assertRaisesRegex(ValueError, "separate"):
            runtime_selection(self.root, self.release)

    def test_config_symlink_outside_release_is_rejected(self):
        path = self.root / CONFIG_PATH
        outside = self.root.parent / "outside.json"
        path.rename(outside)
        path.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "escapes"):
            read_config(self.root, self.release)

    def test_structure_check_can_precede_model_download(self):
        (self.root / "package/models/llm").rmdir()
        with self.assertRaisesRegex(ValueError, "Missing inference weights"):
            runtime_selection(self.root, self.release)
        self.assertEqual(runtime_selection(self.root, self.release, require_models=False)
                         ["weights"]["llm"], self.root / "package/models/llm")

    def test_unknown_document_fields_or_format_are_rejected(self):
        config = configuration(self.flags)
        for invalid in ({**config, "timeout": 50}, {**config, "format": "other"}):
            self.bind(invalid)
            with self.assertRaisesRegex(ValueError, "format"):
                read_config(self.root, self.release)


if __name__ == "__main__":
    unittest.main()
