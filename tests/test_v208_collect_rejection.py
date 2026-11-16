import copy
import unittest

from v208_collect_rejection import audit
from v208_rejection import trial_seed


class Environment:
    def __init__(self):
        self.calls = []
        self.state = {"text": "old"}

    def get_state(self):
        return copy.deepcopy(self.state)

    def get_state_hash(self):
        # Model the official canonicalizer omitting some free-text fields.
        return "same-canonical-hash"

    def get_tool_calls(self):
        return copy.deepcopy(self.calls)

    def validate(self, name, arguments):
        return {"ok": name in {"notes.write", "notes.read"}}

    def call(self, name, arguments):
        self.calls.append({"name": name, "arguments": copy.deepcopy(arguments)})
        if name == "notes.write":
            self.state["text"] = arguments["text"]
        return {"ok": True, "value": self.state["text"]}


class RejectionCollectionTests(unittest.TestCase):
    def setUp(self):
        self.catalog = {
            "notes.write": {
                "name": "notes.write", "kind": "write",
                "parameters": {"properties": {"text": {"x-match": "fuzzy"}}},
            },
            "notes.read": {"name": "notes.read", "kind": "read"},
        }
        self.call = {"name": "notes.write", "arguments": {"text": "new"}}
        self.row = {
            "id": "source", "audio_text": "Write new", "history": [],
            "context": {"installed_apps": {"notes": {"tools": list(self.catalog)}}},
            "label": {"tool_calls": [self.call], "final_state": {"text": "new"}},
        }
        self.prediction = {
            "id": "source", "tool_calls": [copy.deepcopy(self.call)],
            "state_hash": "same-canonical-hash",
        }
        self.trace = {
            "id": "source", "sampling_trial": 1,
            "sampling_seed": trial_seed("source", 1), "elapsed_seconds": 2.0,
            "watchdog_seconds": 30, "watchdog_kind": "spawn-process-sigkill",
            "stop_reason": "final_text", "timed_out": False, "execution_error": False,
            "trace": [
                {"executed": copy.deepcopy(self.call), "finish_reason": "stop",
                 "result": {"ok": True, "value": "new"}},
                {"final_text": True, "finish_reason": "stop"},
            ],
        }

    def run_audit(self):
        return audit(
            self.row, self.prediction, self.trace, 1, catalog=self.catalog,
            env_factory=lambda source: Environment(), initial_hash="same-canonical-hash",
        )

    def test_exact_replay_yields_only_visible_model_input(self):
        report, trajectory = self.run_audit()
        self.assertTrue(report["accepted"])
        self.assertEqual(report["score"], 1)
        self.assertNotIn("label", trajectory["item"])
        self.assertEqual(trajectory["steps"][0]["action"], self.call)

    def test_wrong_text_cannot_pass_an_unchanged_canonical_hash(self):
        self.prediction["tool_calls"][0]["arguments"]["text"] = "NEW"
        self.trace["trace"][0]["executed"] = copy.deepcopy(self.prediction["tool_calls"][0])
        self.trace["trace"][0]["result"]["value"] = "NEW"
        report, trajectory = self.run_audit()
        self.assertIn("full_final_state_mismatch", report["reasons"])
        self.assertIn("requested_writes_mismatch", report["reasons"])
        self.assertIsNone(trajectory)

    def test_fabricated_observation_and_extra_write_are_rejected(self):
        self.trace["trace"][0]["result"]["value"] = "fabricated"
        self.assertIn("replayed_observation_mismatch", self.run_audit()[0]["reasons"])
        self.setUp()
        self.prediction["tool_calls"].append(copy.deepcopy(self.call))
        self.trace["trace"].insert(1, copy.deepcopy(self.trace["trace"][0]))
        report, trajectory = self.run_audit()
        self.assertIn("requested_writes_mismatch", report["reasons"])
        self.assertIsNone(trajectory)

    def test_timeouts_errors_changed_seeds_and_truncation_never_enter_data(self):
        for change in (
            {"timed_out": True}, {"execution_error": True}, {"watchdog_fired": True},
            {"elapsed_seconds": 30.01}, {"sampling_seed": 123},
            {"stop_reason": "generation_budget"},
        ):
            self.setUp()
            self.trace.update(change)
            with self.subTest(change=change):
                self.assertFalse(self.run_audit()[0]["accepted"])
        self.setUp()
        self.trace["trace"][0]["finish_reason"] = "length"
        self.assertFalse(self.run_audit()[0]["accepted"])


if __name__ == "__main__":
    unittest.main()
