"""Analysis totals never infer correctness and require joined actual call traces."""

import unittest

from c_empty_analysis import analyse, compare, current_text


class EmptyAnalysisTests(unittest.TestCase):
    def test_current_turn_selected_by_identity_not_position(self):
        trace = {
            "asr_segments": [
                {"audio": "fixture.wav", "text": "current"},
                {"audio": "fixture_u1.wav", "text": "history"},
            ]
        }
        self.assertEqual(current_text(trace, "fixture"), "current")
        self.assertIsNone(current_text(trace, "absent"))
        with self.assertRaises(ValueError):
            current_text({"asr_segments": [trace["asr_segments"][0]] * 2}, "fixture")

    def fixture(self):
        sample = {
            "context": {"installed_apps": {"grocery": {}, "notes": {}}},
            "history": [{"role": "user"}, {"role": "assistant"}],
        }
        call = {"name": "grocery.search", "arguments": {"query": "fixture"}}
        samples = {"a": sample, "b": sample}
        predictions = {"a": {"tool_calls": []}, "b": {"tool_calls": [call]}}
        traces = {
            "a": {
                "trace": [],
                "asr_segments": [{"audio": "a.wav", "text": "nếu fixture"}],
                "stop_reason": "final_text",
            },
            "b": {
                "trace": [{"executed": call}],
                "asr_segments": [{"audio": "b.wav", "text": "nếu fixture"}],
            },
        }
        return samples, predictions, traces, {"grocery.search": {"kind": "read"}}

    def test_counts_follow_catalogue_kinds_and_do_not_label_read_as_error(self):
        details, summary = analyse(*self.fixture())
        self.assertEqual(summary["empty"], 1)
        self.assertEqual(summary["nonempty_signals"]["single_read_stop"], 1)
        self.assertEqual(summary["condition_writes_nonempty"]["nếu"], {"0": 1})
        self.assertEqual(summary["empty_history_distribution"], {1: 1})
        self.assertNotIn("errors", summary)
        self.assertEqual(
            compare(details, details),
            {"both": 1, "only_e4": 0, "only_e6": 0, "union": 1},
        )

    def test_coverage_or_recorded_call_mismatch_fails_closed(self):
        samples, predictions, traces, specs = self.fixture()
        with self.assertRaises(ValueError):
            analyse(samples, {"a": predictions["a"]}, traces, specs)
        traces["b"]["trace"] = []
        with self.assertRaises(ValueError):
            analyse(samples, predictions, traces, specs)

    def test_runtime_failure_is_separate_from_intentional_empty(self):
        samples, predictions, traces, specs = self.fixture()
        traces["a"]["execution_error"] = "CUDA out of memory"
        traces["b"]["execution_error"] = "failure after a recorded read"
        details, summary = analyse(samples, predictions, traces, specs)
        self.assertEqual(summary["empty"], 1)
        self.assertEqual(summary["empty_timeouts"], 0)
        self.assertEqual(summary["empty_execution_errors"], 1)
        self.assertEqual(summary["recorded_execution_errors"], 2)
        self.assertTrue(all(row["execution_error"] for row in details))


if __name__ == "__main__":
    unittest.main()
