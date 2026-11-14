"""Invented catalog/request fixtures; no public sample content."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from scripts.v26_counters import (
    app_keywords,
    read_rows,
    reference_predictions,
    summarize,
)

CATALOG = {
    "apps": [
        {
            "id": "orchard",
            "description": "orchard, apples",
            "tools": [
                {"name": "orchard.list", "kind": "read"},
                {"name": "orchard.add", "kind": "write"},
            ],
        },
        {
            "id": "translator",
            "description": "Dịch câu giữa các ngôn ngữ",
            "tools": [{"name": "translator.translate", "kind": "read"}],
        },
        {
            "id": "sys",
            "description": "system",
            "tools": [{"name": "sys.ask_missing_info", "kind": "meta"}],
        },
    ]
}


def event(name, result=None, arguments=None):
    return {
        "executed": {"name": name, "arguments": arguments or {}},
        "result": {"ok": True} if result is None else result,
    }


def fixture(events, text="orchard", **trace_overrides):
    samples = {
        "fixture": {
            "audio": "request.wav",
            "context": {"installed_apps": ["orchard", "sys"]},
            "history": [],
            # Prove that a label cannot influence the measured behavior.
            "label": {"tool_calls": [{"name": "forbidden.label"}]},
        }
    }
    traces = {
        "fixture": {
            "trace": events,
            "elapsed_seconds": 1.0,
            "watchdog_seconds": 50,
            "asr_segments": [{"audio": "request.wav", "text": text}],
            **trace_overrides,
        }
    }
    predictions = {
        "fixture": {"tool_calls": [e["executed"] for e in events if "executed" in e]}
    }
    return predictions, traces, samples


def measure(data, reference=None, hardware="t4"):
    return summarize(*data, CATALOG, {"orchard", "sys"}, reference, hardware)[0]


class CounterTests(unittest.TestCase):
    def test_empty_then_ask_and_actual_calls_only(self):
        data = fixture(
            [
                {"proposal": {"name": "orchard.add"}},
                event("orchard.list", {"ok": True, "items": []}),
                event("sys.ask_missing_info"),
            ]
        )
        result = measure(data)
        self.assertEqual(result["empty_read_samples"], 1)
        self.assertEqual(result["empty_then_ask"], 1)
        self.assertEqual(result["final_asks"], 1)
        self.assertEqual(result["write_calls"], 0)
        self.assertEqual(result["read_only_stops"], 0)

    def test_proxy_union_not_double_counted(self):
        data = fixture(
            [
                event("orchard.list", {"ok": True, "items": []}),
                event("orchard.add"),
                event("orchard.add"),
            ],
            text="prepare the unrelated object",
        )
        result = measure(data)
        self.assertEqual(result["write_app_unmentioned"], 2)
        self.assertEqual(result["write_after_empty_read"], 2)
        self.assertEqual(result["spurious_write_proxy"], 2)
        self.assertEqual(result["spurious_write_proxy_samples"], 1)

    def test_order_and_failed_reads(self):
        data = fixture(
            [
                event("orchard.add"),
                event("orchard.list", {"ok": False, "items": []}),
                event("orchard.add"),
                event("orchard.list", {"ok": True, "items": [], "other": [1]}),
            ]
        )
        result = measure(data)
        self.assertEqual(result["empty_read_samples"], 0)
        self.assertEqual(result["write_after_empty_read"], 0)
        self.assertEqual(result["spurious_write_proxy"], 0)

    def test_history_mentions_and_token_boundaries(self):
        data = fixture([event("orchard.add")], text="orchardist")
        self.assertEqual(measure(data)["write_app_unmentioned"], 1)
        data[2]["fixture"]["history"] = [
            {"role": "assistant", "text": "The ORCHARD is ready"}
        ]
        self.assertEqual(measure(data)["write_app_unmentioned"], 0)
        data[2]["fixture"]["history"] = [{"role": "user", "audio": "prior.wav"}]
        data[1]["fixture"]["asr_segments"].append(
            {"audio": "prior.wav", "text": "apples"}
        )
        self.assertEqual(measure(data)["write_app_unmentioned"], 0)

    def test_tool_feedback_and_installed_apps_not_mentions(self):
        data = fixture(
            [
                event("orchard.list", {"ok": True, "items": ["orchard"]}),
                event("orchard.add"),
            ],
            text="do it",
        )
        data[2]["fixture"]["history"] = [
            {"role": "assistant", "tool_results": ["orchard"]}
        ]
        self.assertEqual(measure(data)["write_app_unmentioned"], 1)

    def test_missing_asr_not_assumed_unmentioned(self):
        data = fixture([event("orchard.add")], asr_segments=[])
        result = measure(data)
        self.assertEqual(result["write_app_unmentioned"], 0)
        self.assertEqual(result["write_app_mention_unknown"], 1)
        self.assertEqual(result["missing_asr_clips"], 1)

    def test_missing_asr_still_allows_known_mention(self):
        data = fixture([event("orchard.add")])
        data[2]["fixture"]["history"] = [{"role": "user", "audio": "missing.wav"}]
        self.assertEqual(measure(data)["write_app_mention_unknown"], 0)

    def test_translator_requires_comparison_evidence(self):
        data = fixture(
            [
                event(
                    "translator.translate",
                    {"ok": True, "translation": "invented  phrase"},
                    {"text": "invented phrase"},
                ),
                event(
                    "translator.translate",
                    {"ok": True, "translated": False},
                    {"text": "different phrase"},
                ),
            ]
        )
        result = measure(data)
        self.assertEqual(result["translator_unchanged"], 1)
        self.assertEqual(result["translator_comparison_unknown"], 1)

    def test_recovery_contract(self):
        data = fixture(
            [
                {
                    "controller_recovery": {
                        "fired": True,
                        "produced_nonempty_list": True,
                    }
                },
                {"controller_recovery": {"fired": False}},
                {
                    "controller_recovery": {
                        "fired": True,
                        "result": {"ok": True, "items": []},
                    }
                },
                {"controller_recovery": {"fired": True}},
            ]
        )
        result = measure(data)
        self.assertEqual(result["recovery_fired"], 3)
        self.assertEqual(result["recovery_nonempty"], 1)
        self.assertEqual(result["recovery_result_unknown"], 1)
        data[1]["fixture"]["trace"].append({"controller_recovery": {"status": "maybe"}})
        with self.assertRaises(TypeError):
            measure(data)

    def test_watchdog_and_hardware_not_guessed(self):
        data = fixture([], elapsed_seconds=50.8, timed_out=True)
        result = measure(data)
        self.assertEqual(result["timeouts_at_50s"], 1)
        self.assertEqual(result["samples_over_27_5s_on_t4"], 1)
        data[1]["fixture"]["watchdog_seconds"] = 30
        result = measure(data, hardware="unknown")
        self.assertIsNone(result["timeouts_at_50s"])
        self.assertIsNone(result["samples_over_27_5s_on_t4"])

    def test_timing_is_strictly_greater_than_threshold(self):
        data = fixture([], elapsed_seconds=27.5)
        self.assertEqual(measure(data)["samples_over_27_5s_on_t4"], 0)
        data[1]["fixture"]["elapsed_seconds"] = float("nan")
        with self.assertRaises(ValueError):
            measure(data)

    def test_identity_groups_and_order(self):
        data = fixture([event("orchard.list"), event("orchard.add")])
        reference = copy.deepcopy(data[0])
        self.assertEqual(measure(data, reference)["identity"]["seen_apps"]["pct"], 100)
        self.assertIsNone(measure(data, reference)["identity"]["new_apps"]["pct"])
        reference["fixture"]["tool_calls"].reverse()
        data[2]["fixture"]["context"]["installed_apps"].append("translator")
        result = measure(data, reference)
        self.assertEqual(result["identity"]["new_apps"]["pct"], 0)
        self.assertEqual(result["identity"]["new_apps"]["samples"], 1)

    def test_watchdog_call_journal_without_result_trace(self):
        data = fixture([], elapsed_seconds=50.9, timed_out=True, asr_segments=[])
        data[0]["fixture"]["tool_calls"] = [
            event("orchard.list")["executed"],
            event("orchard.add")["executed"],
        ]
        result = measure(data)
        self.assertEqual(result["write_calls"], 1)
        self.assertEqual(result["trace_event_gap_samples"], 1)
        self.assertEqual(result["missing_result_events"], 2)
        self.assertEqual(result["read_result_unknown"], 1)
        self.assertEqual(result["empty_read_samples"], 0)
        self.assertEqual(result["write_after_empty_read"], 0)
        self.assertEqual(result["write_after_empty_unknown"], 1)
        self.assertEqual(result["spurious_write_proxy_unknown"], 1)
        self.assertEqual(result["timeouts_at_50s"], 1)

    def test_empty_prediction_is_not_read_only(self):
        self.assertEqual(measure(fixture([]))["read_only_stops"], 0)
        self.assertEqual(
            measure(fixture([event("orchard.list")]))["read_only_stops"], 1
        )

    def test_mismatch_and_unknown_tool_fail_closed(self):
        data = fixture([event("orchard.add")])
        data[0]["fixture"]["tool_calls"] = []
        with self.assertRaises(ValueError):
            measure(data)
        with self.assertRaises(ValueError):
            measure(fixture([event("unknown.add")]))
        with self.assertRaises(ValueError):
            measure(fixture([]), {"different": {"tool_calls": []}})

    def test_catalog_keywords_must_have_catalog_provenance(self):
        catalog = copy.deepcopy(CATALOG)
        catalog["apps"][1]["description"] = "unrelated description"
        with self.assertRaises(ValueError):
            app_keywords(catalog)

    def test_duplicate_ids_and_reference_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "public.jsonl"
            path.write_text('{"id":"fixture","tool_calls":[]}\n' * 2)
            with self.assertRaises(ValueError):
                read_rows([path])
            path.write_text('{"id":"fixture","tool_calls":[]}\n')
            trace = Path(directory) / "public.traces.jsonl"
            trace.write_text(json.dumps({"id": "fixture", "trace": []}) + "\n")
            self.assertEqual(
                reference_predictions([trace])["fixture"]["tool_calls"], []
            )
            trace.write_text(
                json.dumps({"id": "fixture", "trace": [event("orchard.add")]}) + "\n"
            )
            with self.assertRaises(ValueError):
                reference_predictions([trace])


if __name__ == "__main__":
    unittest.main()
