import copy
import unittest
from types import SimpleNamespace

from prepare_retrieval_audio import qualify, rebind_policy, rewrite_notebook


class RetrievalPreparationTests(unittest.TestCase):
    def test_notebook_command_keeps_paths_and_all_candidate_arguments(self):
        source = (
            'command = [str(PACKAGE / "scripts/paired_main_audio.py"), '
            '"--runtime-reference", str(PACKAGE / "configs/control-runtime.json")]\n'
            'print("paired-main", "oldhash")\n'
        )
        notebook = {"cells": [{"cell_type": "code", "source": source.splitlines(True)}]}
        result = rewrite_notebook(
            notebook,
            "oldhash",
            "newhash",
            ["main-bm25", "main-quota"],
            ['"--calibration"', 'str(PACKAGE / "configs/retrieval-policy.json")'],
        )
        from pathlib import Path

        namespace = {"PACKAGE": Path("package")}
        exec("".join(result["cells"][0]["source"]).split("print(")[0], namespace)  # noqa: S102 -- fixed synthetic notebook fixture
        self.assertEqual(
            namespace["command"],
            [
                "package/scripts/paired_retrieval_audio.py",
                "--runtime-reference",
                "package/configs/control-runtime.json",
                "--arm",
                "main-bm25",
                "--arm",
                "main-quota",
                "--calibration",
                "package/configs/retrieval-policy.json",
            ],
        )
        self.assertEqual("".join(notebook["cells"][0]["source"]), source)
        for altered in (
            source.replace("control-runtime.json", "changed.json"),
            source * 2,
        ):
            with self.assertRaises(ValueError):
                rewrite_notebook(
                    {"cells": [{"cell_type": "code", "source": [altered]}]},
                    "old",
                    "new",
                    ["main-bm25"],
                    [],
                )

    def test_mac_gate_excludes_gold_bad_empty_and_uncertain_gain(self):
        good = {
            "platform": "mac-mlx",
            "partition": "dev-A",
            "input_mode": "audio",
            "control_id": "main-e5",
            "samples": 152,
            "source_verified": True,
            "delta_points": 2,
            "ci95": [-0.1, 4.1],
            "false_empty_candidate": 10,
            "false_empty_control": 8,
        }
        qualify(["main-quota"], {"main-quota": good})
        mechanism = {
            "control_id": "main-bm25",
            "samples": 152,
            "source_verified": True,
            "delta_points": 0.1,
        }
        qualify(
            ["main-bm25-reverse"],
            {"main-bm25-reverse": {**good, "mechanism_control": mechanism}},
        )
        for invalid in [
            {},
            {**mechanism, "delta_points": 0},
            {**mechanism, "delta_points": -1},
            {**mechanism, "delta_points": float("nan")},
            {**mechanism, "control_id": "main-e5"},
            {**mechanism, "samples": 151},
            {**mechanism, "source_verified": False},
        ]:
            with (
                self.subTest(mechanism=invalid),
                self.assertRaisesRegex(ValueError, "matched BM25 audio"),
            ):
                qualify(
                    ["main-bm25-reverse"],
                    {"main-bm25-reverse": {**good, "mechanism_control": invalid}},
                )
        for key, value in [
            ("input_mode", "gold"),
            ("control_id", "base-e5"),
            ("delta_points", 0),
            ("delta_points", float("nan")),
            ("ci95", [-0.5, 4]),
            ("ci95", []),
            ("false_empty_candidate", 11),
            ("source_verified", False),
        ]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                qualify(["main-quota"], {"main-quota": {**good, key: value}})

    def test_portable_rebinding_preserves_decisions_and_rejects_label_envelopes(self):
        source = {
            "manifest_sha256": "source",
            "examples_sha256": "same",
            "original_manifest_sha256": "original",
        }
        target = {
            "manifest_sha256": "portable",
            "examples_sha256": "same",
            "original_manifest_sha256": "portable-member",
        }
        config = {
            "partition": "train-heldout",
            "excluded_source_ids": ["held"],
            "bank_pin": {**source, "retrieval_source_sha256": "code"},
            "minimum_support": 5,
            "minimum_precision": 0.9,
            "selected": {"threshold": None, "support": 0, "precision": None},
        }
        spec = {"source_pin": source, "runtime_pin": target}
        bank = SimpleNamespace(
            pin={**target, "retrieval_source_sha256": "code"}, examples=[{"id": "demo"}]
        )
        before = copy.deepcopy(config)
        rebased = rebind_policy(config, spec, bank)
        self.assertEqual(config, before)
        self.assertEqual(rebased["selected"], config["selected"])
        self.assertEqual(rebased["bank_pin"], bank.pin)
        for changed in [
            {**config, "observations": [{"gold_empty": True}]},
            {**config, "excluded_source_ids": ["demo"]},
            {**config, "partition": "dev-A"},
            {
                **config,
                "bank_pin": {**config["bank_pin"], "retrieval_source_sha256": "other"},
            },
        ]:
            with self.subTest(config=changed), self.assertRaises(ValueError):
                rebind_policy(changed, spec, bank)
        badspec = {**spec, "runtime_pin": {**target, "examples_sha256": "changed"}}
        with self.assertRaisesRegex(ValueError, "changed"):
            rebind_policy(config, badspec, bank)


if __name__ == "__main__":
    unittest.main()
