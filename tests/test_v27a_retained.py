import copy
import unittest

from v27a_retained import retained_contract, select_record


class RetainedCheckpointTests(unittest.TestCase):
    def fixture(self):
        spec = {"job": "training", "base_sha256": {"base": "pin"}, "adapter_sha256": {"old": "pin"}}
        binding = {"arm": "G1d", "mode": "continuation", "sources_seen": 2600,
                   "spec_sha256": "terminal-spec", "job": "training"}
        plan = {"job": "training", "mode": "continuation", "config": {"arm_name": "G1d"},
                "pins": {"train": "pin"}, "g1_review": {"verdict": "GO"}}
        provenance = {"job": "training", "file_pins": plan["pins"],
                      "g1_review": plan["g1_review"], "base_pins": spec["base_sha256"]}
        record = {"state": {"sources_seen": 1440, "cursor": 1440, "epoch": 0,
                  "updates": 360, "attempted_updates": 360, "skips": 0,
                  "nonfinite_loss": False, "nonfinite_gradient": False, "training_seconds": 100.0},
                  "epoch_end": False, "final_all_data": True,
                  "adapter_sha256": {"adapter_model.safetensors": "middle", "adapter_config.json": "config"}}
        return spec, binding, plan, record, provenance

    def test_exact_middle_weights_replace_terminal_identity_without_changing_contract(self):
        spec, binding, plan, record, provenance = self.fixture()
        before = copy.deepcopy(spec)
        selected, evidence = select_record(spec, binding, plan, record, provenance, "record", "provenance")
        self.assertEqual(selected["adapter_sha256"]["adapter_model.safetensors"], "middle")
        self.assertEqual(selected["base_sha256"], before["base_sha256"])
        self.assertEqual(spec, before)
        self.assertNotIn("spec_sha256", evidence)
        self.assertTrue(retained_contract(evidence))

    def test_incomplete_nonfinite_wrong_arm_and_wrong_provenance_are_rejected(self):
        for change in ("arm", "final-count", "middle-count", "skips", "nonfinite", "source", "base", "adapter", "time"):
            with self.subTest(change=change):
                spec, binding, plan, record, provenance = self.fixture()
                if change == "arm": binding["arm"] = "G1a"
                elif change == "final-count": binding["sources_seen"] = 2472
                elif change == "middle-count": record["state"]["sources_seen"] = 1080
                elif change == "skips": record["state"]["skips"] = 1
                elif change == "nonfinite": record["state"]["nonfinite_gradient"] = True
                elif change == "source": provenance["file_pins"] = {}
                elif change == "base": provenance["base_pins"] = {}
                elif change == "adapter": record["adapter_sha256"] = {}
                elif change == "time": record["state"]["training_seconds"] = float("nan")
                with self.assertRaises(ValueError):
                    select_record(spec, binding, plan, record, provenance, "record", "provenance")
