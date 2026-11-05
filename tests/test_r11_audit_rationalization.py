import copy
import json
import tempfile
import unittest
from pathlib import Path

from r11_audit_rationalization import audit, read_rollouts

from lifemate.data import make_input


class FakeEnv:
    def __init__(self, *args, **kwargs):
        self.calls = []

    def get_state(self):
        return {"done": bool(self.calls)}

    def call(self, name, arguments):
        self.calls.append({"name": name, "arguments": arguments})
        return {"ok": True, "value": "real observation"}

    def get_tool_calls(self):
        return self.calls

    def get_state_hash(self):
        return str(bool(self.calls))


class FakeRuntime:
    ToolEnv = FakeEnv

    @staticmethod
    def state_hash(state):
        return str(state["done"])


class AuditRationalizationTests(unittest.TestCase):
    def setUp(self):
        call = {"name": "act", "arguments": {"id": "a"}}
        self.raw = {
            "a": {
                "id": "a",
                "context": {"installed_apps": {}},
                "history": [],
                "audio_text": "Làm việc này",
                "label": {"tool_calls": [call], "final_state": {"done": True}},
            }
        }
        self.accepted = [
            {
                "id": "a:r3:1",
                "source_id": "a",
                "item": make_input(self.raw["a"], "train"),
                "steps": [
                    {
                        "action": call,
                        "result": {"ok": True, "value": "real observation"},
                    }
                ],
                "replay_hash": "True",
            }
        ]
        self.records = [
            {
                "id": "a",
                "trial": t,
                "prediction": {"tool_calls": [call], "state_hash": "True"},
                "metrics": {
                    "score_with_recorded_timeouts": int(t > 0),
                    "hash_valid": True,
                    "schema_rejections": 0,
                },
            }
            for t in range(5)
        ]
        self.prior = copy.deepcopy(self.accepted)

    def run_audit(self):
        return audit(
            self.accepted, self.records, self.raw, self.prior, FakeRuntime, Path("data")
        )

    def test_rescue_is_distinct_from_new_target_and_repeat_rollouts(self):
        result = self.run_audit()
        self.assertEqual(result["pilot_yield"]["new_correct_rollouts"], 4)
        self.assertEqual(result["accepted_unique_trajectories"], 1)
        self.assertEqual(result["exact_gold_call_trajectories"], 1)
        self.assertEqual(result["exact_prior_training_duplicates"], 1)
        self.assertEqual(result["rescue_by_call_novelty"], {"rescued_gold_calls": 1})

    def test_disk_rollouts_preserve_five_trials_for_one_source(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rollouts.jsonl"
            path.write_text("".join(json.dumps(r) + "\n" for r in self.records))
            self.records = read_rollouts(path)
            self.assertEqual(self.run_audit()["pilot_yield"]["new_correct_rollouts"], 4)
            self.records.append(copy.deepcopy(self.records[-1]))
            with self.assertRaisesRegex(ValueError, "duplicate"):
                self.run_audit()

    def test_modified_request_or_observation_is_rejected(self):
        original = copy.deepcopy(self.accepted)
        self.accepted[0]["item"]["request"] += " Hint: act"
        with self.assertRaisesRegex(ValueError, "Input differs"):
            self.run_audit()
        self.accepted = original
        self.accepted[0]["steps"][0]["result"]["value"] = "fabricated"
        with self.assertRaisesRegex(ValueError, "Observation differs"):
            self.run_audit()

    def test_nested_hint_fields_are_rejected(self):
        self.accepted[0]["steps"][0]["oracle_names"] = ["act"]
        with self.assertRaisesRegex(ValueError, "Unstripped step"):
            self.run_audit()

    def test_successful_unique_trajectory_cannot_be_dropped(self):
        self.accepted = []
        with self.assertRaisesRegex(ValueError, "omits"):
            self.run_audit()

    def test_replay_hash_must_match_train_gold_state(self):
        self.raw["a"]["label"]["final_state"]["done"] = False
        with self.assertRaisesRegex(ValueError, "hash replay"):
            self.run_audit()


if __name__ == "__main__":
    unittest.main()
