"""Reject parent substitutions and incomplete G1 public checkpoints."""

import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path

import test_v26a_measure as measure_tests
import test_v26a_score as score_tests
from v26a_kaggle import checkpoint_reads
from v26a_measure import revised_public
from v26a_public import (
    bind_checkpoint,
    checkpoint_evidence,
    frozen_controller,
    passed_pilot_checkpoint,
)
from v26a_score import pilot_gate
from v26a_training_plan import sha

from lifemate.run_io import atomic_json


class G1PublicCheckpointTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.job = "v26a-g1a-mid-fixture"
        self.prefix = "fit/checkpoints/c00001440"
        self.plan = {
            "job": self.job,
            "training": True,
            "mode": "mid",
            "pins": {"code": "fixed"},
            "g1_review": {"verdict": "GO"},
            "pilot_gate": {"verdict": "PASS", "training_sha256": "mix"},
            "config": {"arm_name": "G1a", "pool_pins": {"G1_MIX": "mix"}},
        }
        self.state = {
            "epoch": 0,
            "cursor": 1440,
            "sources_seen": 1440,
            "training_seconds": 1000,
        }
        pins = {
            "adapter_config.json": "new-config",
            "adapter_model.safetensors": "new-weights",
        }
        self.record = {"state": self.state, "adapter_sha256": pins}
        atomic_json(self.root / self.prefix / "training.json", self.record)
        atomic_json(
            self.root / self.prefix / "input-provenance.json",
            {
                "job": self.job,
                "file_pins": self.plan["pins"],
                "g1_review": self.plan["g1_review"],
            },
        )
        spec = {
            "job": self.job,
            "alpha": 1,
            "adapter_directory": "adapter",
            "checkpoint_record": "training.json",
            "adapter_sha256": pins,
            "checkpoint_record_sha256": sha(self.root / self.prefix / "training.json"),
            "training_provenance_sha256": sha(
                self.root / self.prefix / "input-provenance.json"
            ),
            "controller": {"date_table": True},
            "asr_sha256": {},
            "base_sha256": {},
            "evaluation_manifest_sha256": "fixed-panel",
        }
        self.spec = spec
        self.plan["config"]["evaluation_spec"] = copy.deepcopy(spec)
        atomic_json(self.root / "g1-spec.json", spec)
        atomic_json(
            self.root / "fit/latest.json",
            {"sources_seen": 1440, "checkpoint": "c00001440"},
        )
        self.finished = {
            "state": {**self.state, "training_seconds": 1001},
            "stop": "segment-source-limit",
        }
        atomic_json(self.root / "fit/training-finished.json", self.finished)
        atomic_json(self.root / "wall-result.json", {"exit_code": 0})
        self.receipt = {
            "files_sha256": {
                str(p.relative_to(self.root)): sha(p) for p in self.root.rglob("*.json")
            }
        }
        atomic_json(self.root / "collection.json", self.receipt)

    def test_mid_binds_remote_checkpoint_and_tolerates_checkpoint_save_overhead(self):
        spec, evidence = checkpoint_evidence(self.plan, self.root, self.receipt)
        reads = checkpoint_reads({"g1_checkpoint": evidence}, spec)
        self.assertEqual(
            reads[self.prefix + "/adapter/adapter_config.json"], "new-config"
        )
        self.assertNotIn("fit/adapter/adapter_config.json", reads)
        for change in ({"job": "parent"}, {"adapter_directory": "old/adapter"}):
            with self.assertRaises(ValueError):
                checkpoint_reads({"g1_checkpoint": evidence}, spec | change)

    def test_failed_pilot_incomplete_final_wrong_arm_and_parent_are_rejected(self):
        for change in (
            {"mode": "pilot"},
            {"mode": "continuation"},
            {"pilot_gate": {"verdict": "FAIL"}},
            {"config": {**self.plan["config"], "arm_name": "G1b"}},
        ):
            with self.assertRaises(ValueError):
                checkpoint_evidence(self.plan | change, self.root, self.receipt)
        atomic_json(self.root / "g1-spec.json", self.spec | {"job": "v24a-f4-parent"})
        with self.assertRaises(ValueError):
            checkpoint_evidence(self.plan, self.root, self.receipt)

    def test_first_checkpoint_accepts_352_or_360_only_with_its_verified_gate(self):
        self.plan["mode"] = "pilot"
        self.plan["config"]["arm_name"] = "G1f"
        self.plan.pop("pilot_gate")
        for count in (352, 360):
            with self.subTest(count=count):
                prefix = f"fit/checkpoints/c{count:08d}"
                state = {**self.state, "cursor": count, "sources_seen": count}
                atomic_json(
                    self.root / prefix / "training.json", self.record | {"state": state}
                )
                atomic_json(
                    self.root / prefix / "input-provenance.json",
                    {
                        "job": self.job,
                        "file_pins": self.plan["pins"],
                        "g1_review": self.plan["g1_review"],
                    },
                )
                spec = self.spec | {
                    "checkpoint_record_sha256": sha(
                        self.root / prefix / "training.json"
                    ),
                    "training_provenance_sha256": sha(
                        self.root / prefix / "input-provenance.json"
                    ),
                }
                atomic_json(self.root / "g1-spec.json", spec)
                atomic_json(
                    self.root / "fit/latest.json",
                    {
                        "sources_seen": count,
                        "checkpoint": f"c{count:08d}",
                    },
                )
                atomic_json(
                    self.root / "fit/training-finished.json",
                    {
                        "state": state,
                        "stop": "time-budget"
                        if count == 352
                        else "segment-source-limit",
                    },
                )
                receipt = {
                    "files_sha256": {
                        str(p.relative_to(self.root)): sha(p)
                        for p in self.root.rglob("*.json")
                    }
                }
                gate = {
                    "verdict": "PASS",
                    "training_sha256": "mix",
                    "job": self.job,
                    "sources_seen": count,
                }
                _, evidence = checkpoint_evidence(
                    self.plan, self.root, receipt, verified_gate=gate
                )
                self.assertEqual(evidence["mode"], "pilot")
                self.assertEqual(evidence["sources_seen"], count)
                for bad in (
                    None,
                    gate | {"job": "other"},
                    gate | {"sources_seen": count + 8},
                    gate | {"verdict": "FAIL"},
                ):
                    with self.assertRaises(ValueError):
                        checkpoint_evidence(
                            self.plan, self.root, receipt, verified_gate=bad
                        )
                atomic_json(
                    self.root / "fit/training-finished.json",
                    {
                        "state": state | {"nonfinite_gradient": True},
                        "stop": "time-budget",
                    },
                )
                with self.assertRaises(ValueError):
                    checkpoint_evidence(
                        self.plan, self.root, receipt, verified_gate=gate
                    )

    def test_retained_pilot_gate_rejects_changed_score_plan_and_collection(self):
        pilot, parent = score_tests.G1PilotScoreTests().reports()
        plan = {"job": pilot["job"], "config": {"pool_pins": {"G1_MIX": "approved"}}}
        for score in (pilot, parent):
            directory = self.root / "outputs/kaggle" / score["job"]
            atomic_json(directory / "launch/plan.local.json", {"job": score["job"]})
            atomic_json(
                directory / "collected/collection.json",
                {
                    "job": score["job"],
                    "remote_status": "COMPLETE",
                    "files_sha256": {},
                },
            )
            score["plan_sha256"] = sha(directory / "launch/plan.local.json")
            score["collection_sha256"] = sha(directory / "collected/collection.json")
        pilot["parent_plan_sha256"] = parent["plan_sha256"]
        pilot["pilot_gate"] = pilot_gate(pilot, parent)
        parent_path, pilot_path = (
            self.root / "parent-score.json",
            self.root / "pilot-score.json",
        )
        atomic_json(parent_path, parent)
        pilot["parent_score_sha256"] = sha(parent_path)
        atomic_json(pilot_path, pilot)
        self.assertEqual(
            passed_pilot_checkpoint(self.root, plan, pilot_path, parent_path),
            pilot["pilot_gate"],
        )
        for target in (
            parent_path,
            pilot_path,
            self.root / "outputs/kaggle/child/launch/plan.local.json",
            self.root / "outputs/kaggle/parent/collected/collection.json",
        ):
            with self.subTest(target=target):
                original = target.read_bytes()
                target.write_bytes(original + b" ")
                if target == pilot_path:
                    atomic_json(target, pilot | {"value": pilot["value"] - 0.1})
                with self.assertRaises(ValueError):
                    passed_pilot_checkpoint(self.root, plan, pilot_path, parent_path)
                target.write_bytes(original)
        with self.assertRaises(ValueError):
            passed_pilot_checkpoint(self.root, plan, None, parent_path)

    def test_both_public_shards_use_g1_weights_and_explicit_date_recovery_flags(self):
        original = measure_tests.MeasurementTests().fixture(self.root / "source")
        parent_spec = json.loads(base64.b64decode(original["files"]["spec.json"]))
        parent_spec.update(base_sha256={}, evaluation_manifest_sha256="fixed-panel")
        encoded, pin = measure_tests.encoded(parent_spec)
        for shard in (original, original["paired_shard"]):
            shard["files"]["spec.json"] = encoded
            shard["pins"]["spec.json"] = pin
        parent = revised_public(
            original, self.root / "source", "date", "v26a-public-fixture"
        )
        spec, checkpoint = checkpoint_evidence(self.plan, self.root, self.receipt)
        flags = {
            "date_table": True,
            "recover_empty_search": True,
            "untranslated_fallback": False,
        }
        result, selected = bind_checkpoint(
            parent, spec, checkpoint, self.plan["g1_review"], flags, 1
        )
        self.assertEqual(selected["job"], self.job)
        for shard in (result, result["paired_shard"]):
            actual = json.loads(base64.b64decode(shard["files"]["spec.json"]))
            self.assertEqual(actual["adapter_sha256"], self.spec["adapter_sha256"])
            self.assertEqual(actual["controller"], selected["controller"])
            self.assertTrue(actual["controller"]["recover_empty_search"])
            self.assertFalse(actual["controller"]["untranslated_fallback"])
            self.assertEqual(actual["controller"]["max_recovery_calls"], 1)
            self.assertEqual(shard["v26_input_binding"]["spec_sha256"], pin)

    def test_missing_or_date_off_freeze_cannot_select_a_public_stack(self):
        flags = {
            "date_table": True,
            "recover_empty_search": True,
            "untranslated_fallback": False,
        }
        self.assertEqual(
            frozen_controller({"flags": flags, "max_recovery_calls": 1}), (flags, 1)
        )
        for bad in (
            None,
            {},
            {"flags": flags | {"date_table": False}},
            {"flags": flags, "status": "PENDING"},
        ):
            with self.assertRaises(ValueError):
                frozen_controller(bad)


if __name__ == "__main__":
    unittest.main()
