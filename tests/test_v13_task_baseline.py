"""Artificial T026 isolation and watchdog/scorer contracts; no model or real slot."""

import copy
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import v13_task_baseline as baseline
from submission_runtime import HardWatchdog, RecordedEnvironment
from test_submission_runtime import SyntheticEnv

CALL = {"name": "synthetic.write", "arguments": {"value": "test"}}
CATALOG = {"synthetic.write": {"kind": "write", "parameters": {"properties": {}}}}


class ArtificialTask:
    def __init__(self, settings):
        if settings:
            raise ValueError("No expected references in worker settings")

    def __call__(self, row, publish):
        baseline.validate_input(row)
        env = RecordedEnvironment(SyntheticEnv(), publish)
        env.call(CALL["name"], CALL["arguments"])
        if row["audio_text"] == "timeout":
            time.sleep(5)
        return {
            "prediction": {
                "tool_calls": env.get_tool_calls(),
                "state_hash": env.get_state_hash(),
            },
            "trace": {
                "trace": [{"executed": CALL}],
                "timed_out": False,
                "execution_error": False,
            },
        }


class TaskBaselineTests(unittest.TestCase):
    def row(self, ident="fixture", request="ok"):
        return {"id": ident, "audio_text": request, "context": {}, "history": []}

    def reference(self, ident="fixture"):
        return {
            "id": ident,
            "tool_calls": [copy.deepcopy(CALL)],
            "state_hash": "synthetic-state-1",
            "app": "synthetic",
        }

    def prediction(self):
        return {k: v for k, v in self.reference().items() if k != "app"}

    def trace(self):
        return {
            "id": "fixture",
            "trace": [{"executed": copy.deepcopy(CALL)}],
            "elapsed_seconds": 0.1,
        }

    def test_projection_excludes_all_sealed_targets_and_preserves_original_id(self):
        entry = {
            "source_id": "original",
            "slot_id": "synthetic-slot",
            "ok": True,
            "sealed": {
                "task": {"request": "literal", "context": {}, "history": []},
                "spec": {"target_id": "secret", "write": CALL},
            },
            "actual_calls": [CALL],
            "final_hash": "secret-state",
        }
        inputs, refs = baseline.project_tasks([entry])
        self.assertEqual(inputs, [self.row("original", "literal")])
        self.assertEqual(refs[0]["state_hash"], "secret-state")
        inputs[0]["context"]["mutated"] = True
        self.assertEqual(entry["sealed"]["task"]["context"], {})
        with self.assertRaises(ValueError):
            baseline.project_tasks([entry, entry])
        entry["ok"] = False
        with self.assertRaises(ValueError):
            baseline.project_tasks([entry])

    def test_target_fields_nonempty_history_and_worker_reference_settings_refused(self):
        for field in ("tool_calls", "label", "target_id", "state_hash", "spec"):
            with self.assertRaises(ValueError):
                baseline.validate_input({**self.row(), field: "forbidden"})
        with self.assertRaises(ValueError):
            baseline.validate_input({**self.row(), "history": ["prior"]})
        with self.assertRaises(ValueError):
            baseline.TaskSample({"references": []})

    def test_state_hash_gate_timeout_missing_and_error_count_zero(self):
        reference, pred, trace = self.reference(), self.prediction(), self.trace()
        self.assertEqual(
            baseline.score_rows([reference], [pred], [trace], CATALOG)["score"], 100
        )
        for p, t in (
            ({**pred, "state_hash": "wrong"}, trace),
            (pred, {**trace, "timed_out": True}),
            (pred, {**trace, "execution_error": True}),
        ):
            self.assertEqual(
                baseline.score_rows([reference], [p], [t], CATALOG)["score"], 0
            )
        report = baseline.score_rows(
            [reference, self.reference("missing")], [pred], [trace], CATALOG
        )
        self.assertEqual(report["score"], 50)
        self.assertEqual(report["samples"], 2)

    def test_actual_calls_and_duplicate_sources_fail_closed(self):
        for trace in (
            {**self.trace(), "trace": []},
            {**self.trace(), "pending_tool_call": CALL},
            {**self.trace(), "actual_calls_complete": False},
        ):
            with self.assertRaises(ValueError):
                baseline.score_rows(
                    [self.reference()], [self.prediction()], [trace], CATALOG
                )
        with self.assertRaises(ValueError):
            baseline.score_rows(
                [self.reference()], [self.prediction()] * 2, [self.trace()], CATALOG
            )

    def test_cpu2_real_parent_watchdog_and_scorer_success_and_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            watchdog = HardWatchdog(ArtificialTask, {}, seconds=0.3)
            try:
                a = watchdog.run(self.row("ok"), Path(tmp) / "0")
                b = watchdog.run(self.row("timeout", "timeout"), Path(tmp) / "1")
            finally:
                watchdog.close()
            report = baseline.score_rows(
                [self.reference("ok"), self.reference("timeout")],
                [a["prediction"], b["prediction"]],
                [a["trace"], b["trace"]],
                CATALOG,
            )
            self.assertEqual(report["score"], 50)
            self.assertEqual(report["timeouts"], 1)
            self.assertEqual(report["full_success"], 1)
            self.assertEqual(b["prediction"]["tool_calls"], [CALL])
            self.assertTrue(b["trace"]["actual_calls_complete"])

    def test_original_family_is_excluded_by_retained_mmr_bank(self):
        # Exercise the retained selector with artificial metadata, not private bank data.
        from collections import Counter

        bank = baseline.MMRQuotaBank.__new__(baseline.MMRQuotaBank)
        bank.examples = [
            {
                "id": i,
                "apps": ["synthetic"],
                "tool_names": [CALL["name"]],
                "reference_tokens": 10,
                "actual_calls": 1,
            }
            for i in ("original", "other-a", "other-b")
        ]
        bank.docs = {r["id"]: Counter({"test": 1}) for r in bank.examples}
        bank.df, bank.avglen = Counter({"test": 3}), 1
        bank.norms = {r["id"]: 1 for r in bank.examples}
        rows = bank.candidates(
            {
                "request": "test",
                "history": [],
                "context": {"installed_apps": {"synthetic": {}}},
            },
            {CALL["name"]},
            "original",
        )
        self.assertEqual({row["id"] for row in rows}, {"other-a", "other-b"})

    def test_scorer_never_opens_environment(self):
        with patch.object(
            baseline, "load_runtime", side_effect=AssertionError("Replay forbidden")
        ):
            baseline.score_rows(
                [self.reference()], [self.prediction()], [self.trace()], CATALOG
            )


if __name__ == "__main__":
    unittest.main()
