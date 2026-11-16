import copy
import json
import tempfile
import unittest
from pathlib import Path

from score_mac_repair import RULES_SHA256, digest, verify_configs, verify_pair


class MacRepairScoreTests(unittest.TestCase):
    def setUp(self):
        self.rules = Path("research/lifemate/v8-r34-rules.json")
        self.control = {
            "backend": "mlx",
            "controller": "native",
            "timeout": 60,
            "partition": "dev-A",
            "split": "train",
            "asr_model": None,
            "transcripts": None,
            "fewshot_token_budget": 2048,
            "fewshot_provenance": {
                key: "a" * 64
                for key in (
                    "manifest_sha256",
                    "examples_sha256",
                    "original_manifest_sha256",
                )
            },
            "repair_env_arguments": None,
            "output": "control.jsonl",
        }
        self.candidate = {
            **copy.deepcopy(self.control),
            "output": "candidate.jsonl",
            "repair_env_arguments": str(self.rules),
            "argument_repair_rules_sha256": RULES_SHA256,
        }

    def test_only_exact_opt_in_change_passes(self):
        verify_configs(self.control, self.candidate, "gold", self.rules)
        for config in (self.control, self.candidate):
            config["asr_model"] = "asr2"
        verify_configs(self.control, self.candidate, "audio", self.rules)

    def test_wrong_rules_or_unenabled_candidate_rejected(self):
        for patch in (
            {"repair_env_arguments": None},
            {"repair_env_arguments": "other-rules.json"},
            {"argument_repair_rules_sha256": "b" * 64},
        ):
            with (
                self.subTest(patch=patch),
                self.assertRaisesRegex(ValueError, "exact frozen"),
            ):
                verify_configs(
                    self.control, {**self.candidate, **patch}, "gold", self.rules
                )
        with tempfile.TemporaryDirectory() as directory:
            rules = Path(directory) / "rules.json"
            rules.write_text(self.rules.read_text() + " ")
            with self.assertRaisesRegex(ValueError, "frozen R handoff"):
                verify_configs(self.control, self.candidate, "gold", rules)

    def test_extra_factor_and_enabled_control_rejected(self):
        for patch in ({"timeout": 30}, {"max_steps": 11}):
            with self.assertRaisesRegex(ValueError, "Additional paired"):
                verify_configs(
                    self.control, {**self.candidate, **patch}, "gold", self.rules
                )
        with self.assertRaisesRegex(ValueError, "Control must"):
            verify_configs(self.candidate, self.candidate, "gold", self.rules)

    def test_matching_but_wrong_experiment_rejected(self):
        changes = (
            {"backend": "cuda"},
            {"partition": "dev-B"},
            {"timeout": 30},
            {"transcripts": "cached-asr.json"},
            {"fewshot_token_budget": 0},
            {"fewshot_provenance": {}},
            {
                "fewshot_provenance": {
                    **self.control["fewshot_provenance"],
                    "retrieval": "bm25",
                }
            },
        )
        for change in changes:
            with (
                self.subTest(change=change),
                self.assertRaisesRegex(ValueError, "Require Mac"),
            ):
                verify_configs(
                    {**self.control, **change},
                    {**self.candidate, **change},
                    "gold",
                    self.rules,
                )
        with self.assertRaisesRegex(ValueError, "Require Mac"):
            verify_configs(self.control, self.candidate, "audio", self.rules)

    def test_pair_requires_matching_data_source_and_day(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "train").mkdir()
            data = root / "train/train.jsonl"
            data.write_text("input fixture")
            manifest = root / "manifest.json"
            manifest.write_text("manifest fixture")
            paths = [root / "control.jsonl", root / "candidate.jsonl"]
            run = {
                "status": "complete",
                "samples": 152,
                "created_at": "2026-11-05T10:00:00+07:00",
                "source_sha256": {"agent.py": "x"},
                "models": {"llm": "y"},
                "dataset_sha256": digest(data),
                "manifest_sha256": digest(manifest),
                "selection_sha256": "selection",
            }
            records = [{**run, "config": c} for c in (self.control, self.candidate)]
            for path, record in zip(paths, records, strict=True):
                path.with_suffix(".run.json").write_text(json.dumps(record))
            verify_pair(*paths, "gold", self.rules, root, manifest)
            for key, value in (
                ("source_sha256", {}),
                ("models", {}),
                ("dataset_sha256", "bad"),
                ("selection_sha256", "other"),
                ("manifest_sha256", "bad"),
                ("created_at", "2026-11-06T10:00:00+07:00"),
            ):
                paths[1].with_suffix(".run.json").write_text(
                    json.dumps({**records[1], key: value})
                )
                with (
                    self.subTest(key=key),
                    self.assertRaisesRegex(ValueError, "Paired day"),
                ):
                    verify_pair(*paths, "gold", self.rules, root, manifest)
            paths[1].with_suffix(".run.json").write_text(json.dumps(records[1]))
            data.write_text("changed input fixture")
            with self.assertRaisesRegex(ValueError, "Local scoring data"):
                verify_pair(*paths, "gold", self.rules, root, manifest)


if __name__ == "__main__":
    unittest.main()
