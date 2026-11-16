import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from latency_breakdown import pearson, sample_details, summarize


class LatencyTests(unittest.TestCase):
    def test_native_multi_proposal_is_one_generation_and_missing_time_is_unknown(self):
        event = {
            "step": 0,
            "prefill_seconds": 2,
            "generate_seconds": 1,
            "generated_tokens": 10,
            "finish_reason": "stop",
            "prompt_tokens": 500,
            "cached_prompt_tokens": 0,
        }
        trace = {
            "id": "synthetic",
            "elapsed_seconds": 4,
            "asr_seconds": 0,
            "timed_out": False,
            "trace": [event, event],
        }
        item = {"context": {"installed_apps": {}}, "history": []}
        d = sample_details(trace, item, {"tool_calls": []})
        self.assertEqual(d["recorded_turns"], 1)
        self.assertEqual(d["prefill_observed_seconds"], 2)
        self.assertEqual(d["unattributed_seconds"], 1)
        self.assertIsNone(d["tool_seconds"])
        self.assertEqual(
            summarize([d])["sample_distributions"]["tool_seconds"]["missing"], 1
        )

    def test_timeout_terminal_counted_once_and_repeats_from_actual_calls(self):
        trace = {
            "id": "synthetic",
            "elapsed_seconds": 30,
            "asr_seconds": 0,
            "timed_out": True,
            "trace": [
                {
                    "step": 0,
                    "prefill_seconds": 2,
                    "generate_seconds": 1,
                    "finish_reason": "length",
                }
            ],
            "terminal_generation": {
                "prefill_seconds": 3,
                "generate_seconds": 4,
                "finish_reason": None,
            },
        }
        call = {"name": "synthetic.read", "arguments": {}}
        d = sample_details(
            trace,
            {"context": {"installed_apps": {}}, "history": []},
            {"tool_calls": [call, call]},
        )
        self.assertEqual(d["prefill_observed_seconds"], 5)
        self.assertEqual(d["timeout_turn_inferred"], 2)
        self.assertEqual(d["exact_repeated_calls"], 1)
        self.assertIsNone(d["timeout_prompt_tokens"])
        trace["terminal_generation"] = {
            k: v for k, v in trace["trace"][0].items() if k != "step"
        }
        self.assertFalse(
            sample_details(
                trace,
                {"context": {"installed_apps": {}}, "history": []},
                {"tool_calls": []},
            )["terminal_added"]
        )

    def test_correlations_and_inconsistent_duplicate_metrics(self):
        self.assertEqual(pearson([(1, 2), (2, 4), (3, 6)]), 1)
        self.assertIsNone(pearson([(1, 2), (1, 4)]))
        with self.assertRaises(ValueError):
            sample_details(
                {
                    "trace": [
                        {"step": 0, "generated_tokens": 1},
                        {"step": 0, "generated_tokens": 2},
                    ]
                },
                {},
                {},
            )
