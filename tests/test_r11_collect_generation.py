import copy
import os
import unittest
from pathlib import Path

from r11_collect_generation import replay_record, verify_result
from r11_expansion_protocol import trial_seed

from lifemate.data import load_runtime, read_jsonl


class GenerationCollectionTests(unittest.TestCase):
    def setUp(self):
        self.manifest = {
            "job": "smoke",
            "part": "smoke",
            "model": {"hash": "model"},
            "sampling": {"temperature": 0.7},
            "requirements": ["torch==2.11.0", "huggingface-hub==1.10.1"],
        }
        self.tasks = [
            {"source_id": "train_1050", "trial": t, "seed": trial_seed("train_1050", t)}
            for t in range(1, 5)
        ]
        self.records = [
            {"id": t["source_id"], "trial": t["trial"], "seed": t["seed"]}
            for t in self.tasks
        ]
        self.run = {
            "job": "smoke",
            "status": "complete",
            "bundle_sha256": "bundle",
            "rollouts_sha256": "rollouts",
            "tasks": 4,
            "completed_tasks": 4,
            "model": self.manifest["model"],
            "sampling": self.manifest["sampling"],
            "timeout": 30,
            "gpu": ["Tesla T4", "Tesla T4"],
            "runtime": {"torch": "2.11.0+cu130", "huggingface-hub": "1.10.1"},
        }

    def check(self, log=""):
        return verify_result(
            self.manifest, self.tasks, self.run, self.records, "bundle", "rollouts", log
        )

    def test_full_identity_and_exact_order_seed_required(self):
        self.assertEqual(self.check(), {})
        self.records.reverse()
        with self.assertRaisesRegex(ValueError, "reordered"):
            self.check()
        self.records.reverse()
        self.records[0]["seed"] += 1
        with self.assertRaisesRegex(ValueError, "changed"):
            self.check()

    def test_wrong_runtime_gpu_or_hash_rejected(self):
        baseline = copy.deepcopy(self.run)
        for key, value in [
            ("gpu", ["Tesla T4"]),
            ("bundle_sha256", "wrong"),
            ("completed_tasks", 3),
            ("status", "running"),
        ]:
            self.run = {**baseline, key: value}
            with self.assertRaisesRegex(ValueError, "mismatched"):
                self.check()
        self.run = baseline
        self.run["runtime"]["torch"] = "2.10.0"
        with self.assertRaisesRegex(ValueError, "pip differs"):
            self.check()

    def test_historical_smoke_requires_explicit_successful_hub_install(self):
        del self.run["runtime"]["huggingface-hub"]
        for text in [
            "",
            "Collecting huggingface-hub==1.10.1",
            "Successfully installed huggingface-hub-1.10.10",
        ]:
            with self.assertRaisesRegex(ValueError, "exact successful"):
                self.check(text)
        for text in [
            "Successfully installed huggingface-hub-1.10.1 transformers-5.13.0\n",
            "Requirement already satisfied: huggingface-hub==1.10.1 in /packages (1.10.1)\n",
        ]:
            self.assertIn("huggingface-hub", self.check(text))
        self.manifest["part"] = "0"
        with self.assertRaisesRegex(ValueError, "pip differs"):
            self.check("Successfully installed huggingface-hub-1.10.1\n")

    @unittest.skipUnless(
        os.environ.get("LIFEMATE_DATA_ROOT"), "real TRAIN data required"
    )
    def test_actual_environment_replay_rejects_tampered_observation(self):
        root = Path(os.environ["LIFEMATE_DATA_ROOT"])
        raw = next(
            r for r in read_jsonl(root / "train/train.jsonl") if r["id"] == "train_1050"
        )
        runtime = load_runtime(root, "train")
        env = runtime.ToolEnv("train", raw["id"], root=root)
        events = [
            {"executed": c, "result": env.call(c["name"], c.get("arguments", {}))}
            for c in raw["label"]["tool_calls"]
        ]
        self.assertTrue(events)
        record = {
            "id": raw["id"],
            "trial": 1,
            "seed": trial_seed(raw["id"], 1),
            "prediction": {
                "tool_calls": env.get_tool_calls(),
                "state_hash": env.get_state_hash(),
            },
            "trace": {"trace": events},
        }
        stripped = replay_record(record, raw, runtime, root)
        self.assertEqual(
            [s["action"] for s in stripped["steps"]], record["prediction"]["tool_calls"]
        )
        self.assertNotIn("label", stripped)
        record["trace"]["trace"][0]["result"] = {"tampered": True}
        with self.assertRaisesRegex(ValueError, "observation"):
            replay_record(record, raw, runtime, root)


if __name__ == "__main__":
    unittest.main()
