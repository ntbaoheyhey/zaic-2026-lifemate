import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v13_evaluate import evaluate_artifact, source_pair, unique_index


def metric(ident, value, **kwargs):
    return {
        "id": ident,
        "score": value,
        "score_with_recorded_timeouts": value,
        "state_match": value == 1,
        **kwargs,
    }


class V13EvaluationTests(unittest.TestCase):
    def test_paired_bootstrap_aligns_sources_not_row_positions(self):
        a = {"details": [metric("a", 0), metric("b", 0.5), metric("c", 1)]}
        b = {"details": [metric("b", 0.5), metric("c", 0), metric("a", 1)]}
        result = source_pair(a, b, repeats=500)
        self.assertEqual(result["delta_points"], 0)
        self.assertEqual(
            (result["higher"], result["lower"], result["equal"]), (1, 1, 1)
        )
        self.assertEqual(
            result, source_pair(a, {"details": b["details"][::-1]}, repeats=500)
        )
        self.assertLess(result["ci95"][0], 0)
        self.assertGreater(result["ci95"][1], 0)

    def test_duplicate_missing_and_foreign_sources_fail(self):
        a = {"details": [metric("a", 0), metric("b", 1)]}
        for rows in (
            [metric("a", 1)],
            [metric("a", 1), metric("c", 1)],
            [metric("a", 1), metric("a", 1)],
        ):
            with self.assertRaises(ValueError):
                source_pair(a, {"details": rows})
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            unique_index(a["details"], ["a", "a"], "panel")

    def test_failures_remain_zero_even_if_raw_score_is_perfect(self):
        a = {"details": [metric("a", 1), metric("b", 1)]}
        b = {
            "details": [
                metric("a", 1, timed_out=True),
                metric("b", 1, execution_error=True),
            ]
        }
        result = source_pair(a, b, repeats=50)
        self.assertEqual(result["delta_points"], -100)
        self.assertEqual(result["ci95"], [-100, -100])
        self.assertEqual(b["details"][0]["score_with_recorded_timeouts"], 1)

    def test_incomplete_run_and_fabricated_actual_calls_fail_before_scoring(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "predictions.jsonl"
            call = {"name": "notes.write", "arguments": {"text": "test"}}
            pred = {"id": "a", "tool_calls": [call], "state_hash": "x"}
            trace = {
                "id": "a",
                "timed_out": False,
                "execution_error": False,
                "elapsed_seconds": 1,
                "executed_call_count": 1,
                "trace": [],
            }
            path.write_text(json.dumps(pred) + "\n")
            path.with_suffix(".traces.jsonl").write_text(json.dumps(trace) + "\n")
            run = path.with_suffix(".run.json")
            run.write_text(json.dumps({"status": "running", "samples": 1}))
            with patch("v13_evaluate.evaluate_train") as scorer:
                with self.assertRaisesRegex(ValueError, "complete run"):
                    evaluate_artifact(Path(tmp), [{"id": "a"}], path, {}, object())
                run.write_text(json.dumps({"status": "complete", "samples": 1}))
                with self.assertRaisesRegex(ValueError, "Trace execution"):
                    evaluate_artifact(Path(tmp), [{"id": "a"}], path, {}, object())
                scorer.assert_not_called()

    def test_missing_failure_flags_and_uncertain_calls_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "p.jsonl"
            path.write_text(
                json.dumps({"id": "a", "tool_calls": [], "state_hash": "x"}) + "\n"
            )
            path.with_suffix(".run.json").write_text(
                json.dumps({"status": "complete", "samples": 1})
            )
            base = {
                "id": "a",
                "timed_out": False,
                "execution_error": False,
                "elapsed_seconds": 1,
                "trace": [],
            }
            for key, value in (
                ("execution_error", None),
                ("pending_tool_call", {}),
                ("actual_calls_complete", False),
                ("elapsed_seconds", float("nan")),
            ):
                trace = copy.deepcopy(base)
                trace[key] = value
                path.with_suffix(".traces.jsonl").write_text(json.dumps(trace) + "\n")
                with self.assertRaises(ValueError):
                    evaluate_artifact(Path(tmp), [{"id": "a"}], path, {}, object())


if __name__ == "__main__":
    unittest.main()
