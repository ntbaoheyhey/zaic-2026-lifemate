import copy
import json
import tempfile
import unittest
from pathlib import Path

from submission_runtime import HardWatchdog
from test_v19_rollout_execution import ScriptedFactory
from v19_rollout_audit import audit_attempt
from v19_rollout_sampling import generation_seed

CALL = {"name": "fixture.write", "arguments": {"value": 1}}
RESULT = {"ok": True, "done": True, "value": 1}


class NativeFactory(ScriptedFactory):
    def __init__(self, settings):
        super().__init__(settings)
        self.handler.sampler.last_finish_reason = "stop"


class ReplayEnv:
    def __init__(self, source):
        self.calls = []

    def get_tool_calls(self):
        return copy.deepcopy(self.calls)

    def get_state_hash(self):
        return "written" if self.calls else "initial"

    def validate(self, name, arguments):
        return {"ok": name == "fixture.write" and arguments == {"value": 1}}

    def call(self, name, arguments):
        self.calls.append({"name": name, "arguments": copy.deepcopy(arguments)})
        return copy.deepcopy(RESULT)


def fixture(empty=False):
    calls = [] if empty else [copy.deepcopy(CALL)]
    events = (
        []
        if empty
        else [
            {
                "step": 0,
                "model_output": "write",
                "finish_reason": "stop",
                "executed": copy.deepcopy(CALL),
                "result": copy.deepcopy(RESULT),
            }
        ]
    )
    events.append(
        {
            "step": len(events),
            "model_output": "Done",
            "finish_reason": "stop",
            "final_text": True,
        }
    )
    receipt = {
        "source_id": "train-source",
        "attempt": 0,
        "seeds": [
            generation_seed(193, "train-source", 0, i) for i in range(len(events))
        ],
    }
    state = "initial" if empty else "written"
    return (
        {
            "prediction": {
                "id": "train-source",
                "tool_calls": calls,
                "state_hash": state,
            },
            "trace": {
                "id": "train-source",
                "stop_reason": "final_text",
                "training_rollout_only": True,
                "initial_state_hash": "initial",
                "controller_options": {},
                "elapsed_seconds": 2,
                "watchdog_kind": "spawn-process-sigkill",
                "watchdog_seconds": 30,
                "sampling": receipt,
                "trace": events,
            },
        },
        {
            "calls_journaled": True,
            "pending_tool_call": None,
            "tool_calls": copy.deepcopy(calls),
            "state_hash": state,
            "sampling": copy.deepcopy(receipt),
        },
    )


class RolloutAuditTests(unittest.TestCase):
    def audit(self, outcome, progress, **overrides):
        options = {
            "allowed_sources": ["train-source"],
            "heldout_sources": ["heldout"],
            "seed": 193,
            "initial_hash": "initial",
            "reference_hash": "written",
            "reference_calls": [CALL],
            "catalog": {},
            "env_factory": ReplayEnv,
            "controller_options": {},
        }
        options.update(overrides)
        return audit_attempt("train-source", 0, outcome, progress, **options)

    def test_complete_replay_still_requires_semantic_review(self):
        result = self.audit(*fixture())
        self.assertTrue(result["eligible_for_semantic_review"])
        self.assertEqual(result["proxy_score"], 1)
        self.assertFalse(result["training_eligible"])
        self.assertTrue(result["semantic_review_required"])

    def test_empty_proxy_one_does_not_hide_wrong_reference_state(self):
        result = self.audit(*fixture(empty=True), reference_calls=[])
        self.assertEqual(result["proxy_score"], 1)
        self.assertIn("reference_hash_mismatch", result["reasons"])
        self.assertFalse(result["eligible_for_semantic_review"])

    def test_observation_drift_and_extra_calls_refuse_retention(self):
        outcome, progress = fixture()
        outcome["trace"]["trace"][0]["result"]["value"] = 2
        result = self.audit(outcome, progress)
        self.assertIn("replayed_observation_mismatch", result["reasons"])
        outcome, progress = fixture()
        progress["tool_calls"] = []
        result = self.audit(outcome, progress)
        self.assertIn("incomplete_actual_call_journal", result["reasons"])

    def test_partial_errors_truncation_rng_and_unknown_state_refused(self):
        for mutate in (
            lambda o, p: o["trace"].update(stop_reason="hard_timeout"),
            lambda o, p: o["trace"].update(execution_error=True),
            lambda o, p: o["trace"]["trace"][0].update(finish_reason="length"),
            lambda o, p: o["trace"]["trace"][0].update(validation_error="schema"),
            lambda o, p: p["sampling"]["seeds"].__setitem__(0, 1),
            lambda o, p: p.update(pending_tool_call=CALL, state_hash=None),
            lambda o, p: o["trace"].update(trace=[]),
            lambda o, p: o["trace"].update(controller_options={"ask_continues": True}),
            lambda o, p: o["trace"].update(initial_state_hash="drift"),
            lambda o, p: o["trace"]["trace"].reverse(),
            lambda o, p: o["trace"]["trace"][0].update(step=True),
            lambda o, p: o["trace"].update(elapsed_seconds=float("nan")),
        ):
            outcome, progress = fixture()
            mutate(outcome, progress)
            result = self.audit(outcome, progress)
            self.assertFalse(result["eligible_for_semantic_review"])
            self.assertTrue(result["reasons"])

    def test_source_partition_and_stale_environment_are_hard_failures(self):
        with self.assertRaises(ValueError):
            self.audit(*fixture(), heldout_sources=["train-source"])

        class StaleEnv(ReplayEnv):
            def get_state_hash(self):
                return "different"

        with self.assertRaises(ValueError):
            self.audit(*fixture(), env_factory=StaleEnv)

    def test_actual_native_controller_watchdog_and_local_replay(self):
        from test_v19_rollout_execution import SyntheticEnv

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "attempt"
            worker = HardWatchdog(NativeFactory, {}, seconds=30)
            try:
                outcome = worker.run({"id": "source", "attempt": 0}, folder)
            finally:
                worker.close()
            progress = json.loads((folder / "progress.json").read_text())
            result = audit_attempt(
                "source",
                0,
                outcome,
                progress,
                allowed_sources=["source"],
                heldout_sources=["heldout"],
                seed=193,
                initial_hash="state-0",
                reference_hash="state-1",
                reference_calls=[{"name": "synthetic.write", "arguments": {}}],
                catalog={},
                env_factory=lambda source: SyntheticEnv(None),
                controller_options={},
            )
            self.assertTrue(result["eligible_for_semantic_review"], result)
            self.assertTrue(result["reference_hash_matches"])
            self.assertFalse(result["training_eligible"])
