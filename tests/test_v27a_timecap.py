import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import test_v26a_continue as continue_tests
from v26a_continue import resume_plan
from v26a_training_plan import load, sha
from v26a_training_worker import evaluation_reserve, validate
from v27a_timecap import checked_recovery, timecap_evidence

from lifemate.run_io import atomic_json


class G1TimecapRecoveryTests(unittest.TestCase):
    def setUp(self):
        continue_tests.G1ContinuationTests.setUp(self)
        self.plan.update(job="v26a-g1e-final-01", mode="continuation",
                         pilot_gate=self.pilot["pilot_gate"])
        self.plan["config"]["arm_name"] = "G1e"
        self.plan["g1_review"]["arm"] = "G1e"
        self.plan["config"]["charged_seconds"] = 12730.76084147
        self.state = {**self.finished["state"], "cursor": 2472, "sources_seen": 2472,
                      "updates": 618, "attempted_updates": 618, "skips": 0,
                      "nonfinite_loss": False, "nonfinite_gradient": False}
        self.checkpoint = self.root / "fit/checkpoints/c00002472"
        atomic_json(self.checkpoint / "training.json", {"state": self.state})
        atomic_json(self.checkpoint / "input-provenance.json", {"source": "fixture"})
        atomic_json(self.checkpoint / "resume-receipt.json", {
            "fingerprint": self.state["fingerprint"],
            "next_position": {k: self.state[k] for k in ("epoch", "cursor", "sources_seen")},
            "files_sha256": {
                "training.json": sha(self.checkpoint / "training.json"),
                "input-provenance.json": sha(self.checkpoint / "input-provenance.json"),
                "optimizer.pt": "a" * 64, "adapter/adapter_config.json": "b" * 64,
                "adapter/adapter_model.safetensors": "c" * 64,
            },
        })
        atomic_json(self.root / "fit/latest.json", {
            **{k: self.state[k] for k in ("epoch", "cursor", "sources_seen")},
            "checkpoint": "c00002472",
        })
        atomic_json(self.root / "fit/training-finished.json", {
            "state": self.state, "stop": "segment-time-cap",
        })
        atomic_json(self.root / "wall-result.json", {"exit_code": 1, "elapsed_seconds": 33555.816461872})
        self.seal()

    def seal(self):
        atomic_json(self.root / "collection.json", {
            "job": self.plan["job"], "remote_status": "ERROR", "weights_downloaded": False,
            "files_sha256": {str(p.relative_to(self.root)): sha(p)
                             for p in self.root.rglob("*.json") if p.name != "collection.json"},
        })

    def prepare(self, **kwargs):
        return resume_plan(self.plan, self.root, "v26a-g1e-final-02", self.pilot,
                           self.baseline, "continuation", 14, **kwargs)

    def test_exact_recovery_preserves_recipe_and_original_budget(self):
        original = copy.deepcopy(self.plan)
        recovered = self.prepare(timecap_recovery=True)
        self.assertEqual(self.plan, original)
        self.assertEqual(recovered["pins"], original["pins"])
        self.assertEqual(recovered["config"]["arm"], original["config"]["arm"])
        self.assertEqual(recovered["config"]["planned_updates"], 650)
        self.assertEqual(recovered["hard_wall_seconds"], 4113)
        self.assertAlmostEqual(recovered["config"]["charged_seconds"], 46286.577303342)
        self.assertEqual(recovered["resume"]["receipt_sha256"], sha(self.checkpoint / "resume-receipt.json"))
        self.assertEqual(evaluation_reserve(recovered), 180)
        validate(recovered)

    def test_error_is_rejected_without_explicit_recovery(self):
        with self.assertRaises(ValueError):
            self.prepare()

    def test_modified_raw_file_is_rejected(self):
        (self.checkpoint / "training.json").write_text('{}')
        with self.assertRaises(ValueError):
            self.prepare(timecap_recovery=True)

    def test_nonfinite_or_non_timecap_failure_is_rejected_even_if_rehashed(self):
        original = load(self.root / "fit/training-finished.json")
        for kind in ("loss", "gradient", "stop", "cursor", "nan", "skip"):
            with self.subTest(kind=kind):
                record = copy.deepcopy(original)
                if kind == "loss":
                    record["state"]["nonfinite_loss"] = True
                elif kind == "gradient":
                    record["state"]["nonfinite_gradient"] = True
                elif kind == "stop":
                    record["stop"] = "nonfinite-gradient"
                elif kind == "cursor":
                    record["state"]["cursor"] = 2476
                elif kind == "nan":
                    record["state"]["training_seconds"] = float("nan")
                else:
                    record["state"]["skips"] = 1
                (self.root / "fit/training-finished.json").write_text(json.dumps(record))
                self.seal()
                with self.assertRaises(ValueError):
                    self.prepare(timecap_recovery=True)

    def test_missing_optimizer_or_budget_reset_is_rejected(self):
        receipt = load(self.checkpoint / "resume-receipt.json")
        original = copy.deepcopy(receipt)
        del receipt["files_sha256"]["optimizer.pt"]
        atomic_json(self.checkpoint / "resume-receipt.json", receipt)
        self.seal()
        with self.assertRaises(ValueError):
            self.prepare(timecap_recovery=True)
        atomic_json(self.checkpoint / "resume-receipt.json", original)
        self.seal()
        self.plan["config"]["charged_seconds"] = 0
        with self.assertRaises(ValueError):
            timecap_evidence(self.plan, self.root)

    def test_recovery_cannot_enable_generic_probe_deferral(self):
        recovered = self.prepare(timecap_recovery=True)
        for key, value in (("job", "unrelated"), ("mode", "pilot"), ("hard_wall_seconds", 5000)):
            bad = copy.deepcopy(recovered)
            bad[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                evaluation_reserve(bad)
        bad = copy.deepcopy(recovered)
        del bad["v27_timecap_recovery"]
        with self.assertRaises(ValueError):
            evaluation_reserve(bad)
        self.assertEqual(evaluation_reserve({"mode": "continuation"}), 4000)
        self.assertEqual(evaluation_reserve({"mode": "mid"}), 180)

    def test_error_dependency_needs_separate_exact_plan_go(self):
        recovered = self.prepare(timecap_recovery=True)
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            parent_root = repo / "outputs/kaggle" / self.plan["job"]
            shutil.copytree(self.root, parent_root / "collected")
            atomic_json(parent_root / "launch/plan.local.json", self.plan)
            plan_path = repo / "outputs/kaggle" / recovered["job"] / "launch/plan.local.json"
            atomic_json(plan_path, recovered)
            review_path = repo / "outputs/handoff/v22/C/v27C-g1e-recovery-plan.json"
            review = {"verdict": "GO", "plan_sha256": sha(plan_path),
                      "parent_collection_sha256": recovered["v27_timecap_recovery"]["collection_sha256"]}
            atomic_json(review_path, review)
            prior = {"job": self.plan["job"], "status": "failed",
                     "last_remote_status": "ERROR", "session": "V26A"}
            self.assertTrue(checked_recovery(repo, recovered, prior))
            for key, value in (("status", "done"), ("last_remote_status", "COMPLETE"),
                               ("session", "unowned")):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    checked_recovery(repo, recovered, {**prior, key: value})
            for key, value in (("verdict", "NO-GO"), ("plan_sha256", "0" * 64),
                               ("parent_collection_sha256", "0" * 64)):
                atomic_json(review_path, {**review, key: value})
                with self.subTest(key=key), self.assertRaises(ValueError):
                    checked_recovery(repo, recovered, prior)
            self.assertFalse(checked_recovery(repo, {"job": "ordinary"}, prior))


if __name__ == "__main__":
    unittest.main()
