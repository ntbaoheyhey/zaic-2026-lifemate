import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_jobs import digest
from v25_parent_eval import parent_spec, validate_plan
from v25_score_training import kp2_verdict, measurement_contract


class ParentEvaluationTests(unittest.TestCase):
    def test_paired_gate_boundaries_and_missing_measurements(self):
        parent = {
            name: {"complete": True, "value": 80, "empty": 5, "timeouts": 0}
            for name in ("A152", "H20", "SYNTH_HOLD")
        }
        child = copy.deepcopy(parent)
        child["A152"].update(value=79, empty=8)
        child["SYNTH_HOLD"]["value"] = 79
        panels = {"off": parent, "on": child}
        self.assertEqual(kp2_verdict(panels)["value"], "pass")
        for name, key, value in (
            ("A152", "value", 78.99),
            ("A152", "empty", 9),
            ("SYNTH_HOLD", "value", 78.99),
            ("H20", "timeouts", 1),
        ):
            failed = copy.deepcopy(panels)
            failed["on"][name][key] = value
            self.assertEqual(kp2_verdict(failed)["value"], "fail")
        del child["H20"]
        self.assertIsNone(kp2_verdict(panels)["value"])

    def test_upload_contract_rejects_labels_training_and_extended_budget(self):
        plan = {
            "authorization": "USER-APPROVED v25-D K-P2",
            "training": False,
            "hard_wall_seconds": 5400,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "config": {"fixed_fit_spec": {"alpha": 1}},
            "pins": {},
        }
        validate_plan(plan)
        for key, value in (
            ("training", True),
            ("evaluation_labels_uploaded", True),
            ("hard_wall_seconds", 5401),
            ("pins", {"scoring/gold.jsonl": "pin"}),
            ("pins", {"pools/GOLD_ALL.jsonl": "pin"}),
        ):
            bad = {**plan, key: value}
            with self.assertRaisesRegex(ValueError, "label-free"):
                validate_plan(bad)

    def test_selected_parent_is_pinned_without_loading_adapter_weights(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            source = repo / "outputs/kaggle/fixture/collected/fit"
            checkpoint = source / "checkpoints/c00001646/training.json"
            checkpoint.parent.mkdir(parents=True)
            raw = json.dumps(
                {"adapter_sha256": {"adapter_model.safetensors": "tensor-pin"}}
            ).encode()
            checkpoint.write_bytes(raw)
            (source / "input-provenance.json").write_bytes(b'{"job":"fixture"}')
            selected = {
                "checkpoint": "F5-c1646",
                "alpha": 1,
                "source_job": "fixture",
                "source_checkpoint_record_sha256": digest(raw),
                "adapter_sha256": {"adapter_model.safetensors": "tensor-pin"},
                "base_sha256": {"config.json": "base-pin"},
            }
            config = {
                "evaluation_spec": {
                    "base_sha256": selected["base_sha256"],
                    "evaluation_manifest_sha256": "label-free-panel-pin",
                    "asr_sha256": {"model.safetensors": "asr-pin"},
                    "controller": {"max_steps": 10},
                },
                "synth_hold_manifest_sha256": "hold-pin",
                "h20_ids": ["fixture"],
            }
            before = measurement_contract(config)
            spec = parent_spec(repo, config, selected)
            self.assertEqual(spec["adapter_sha256"], selected["adapter_sha256"])
            self.assertEqual(measurement_contract(config), before)
            self.assertEqual(spec["evaluation_manifest_sha256"], "label-free-panel-pin")
            checkpoint.write_bytes(raw + b" ")
            with self.assertRaisesRegex(ValueError, "changed"):
                parent_spec(repo, config, selected)


if __name__ == "__main__":
    unittest.main()
