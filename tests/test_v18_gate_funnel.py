import copy
import json
import math
import tempfile
import unittest
from pathlib import Path

from v18_gate_funnel import (
    RenameCatalog,
    calibrate_eos,
    public_slice,
    s1_gate,
    s2_gate,
    s2_metrics,
)
from v18_s1_score import (
    assess,
    combine,
    digest,
    first_token_probabilities,
    ordered_records,
    select_chunk,
    summarize,
)

from lifemate.native_agent import parse_native_plan


class RenameCatalogTest(unittest.TestCase):
    def test_fp16_logprobs_are_renormalized_before_calibration(self):
        try:
            import mlx.core as mx
        except ImportError:
            self.skipTest("MLX is optional outside the Mac scorer")
        # Rounded logprobs may have an EOS at zero plus nonzero other mass.
        values = mx.array([0.0, -11.0, -6.36], dtype=mx.float16)
        eos, call = first_token_probabilities(values, {0, 1}, 2)
        self.assertLess(eos, 1.0)
        self.assertGreater(call, 0.0)
        self.assertAlmostEqual(eos + call, 1.0, places=6)
        shifted = first_token_probabilities(values.astype(mx.float32) + 20, {0, 1}, 2)
        self.assertAlmostEqual(eos, shifted[0], places=6)
        self.assertAlmostEqual(call, shifted[1], places=6)

    def setUp(self):
        self.spec = {
            "name": "travel.book",
            "description": "Book travel.book to a city",
            "parameters": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "city": {"type": "string", "enum": ["city", "travel.book"]},
                    "people": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {"name": {"type": "string"}},
                            "required": ["name"],
                        },
                    },
                },
                "required": ["city", "people"],
            },
        }
        self.meta = {
            "name": "sys.ask_missing_info",
            "parameters": {
                "type": "object",
                "properties": {
                    "tool_name": {"type": "string"},
                    "params": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["tool_name", "params"],
            },
        }
        self.catalog = {s["name"]: s for s in (self.spec, self.meta)}
        self.rename = RenameCatalog(self.catalog)
        self.call = {
            "name": "travel.book",
            "arguments": {"city": "travel.book", "people": [{"name": "city"}]},
        }

    def test_schema_demo_history_and_target_remain_valid(self):
        target = {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"function": self.call}],
        }
        tools = [{"type": "function", "function": s} for s in self.catalog.values()]
        messages = [
            {
                "role": "system",
                "content": 'Use travel.book.\nCURRENT CONTEXT:\n{"installed_apps":["travel"]}',
            },
            {"role": "user", "content": "travel.book city"},
            copy.deepcopy(target),
            {"role": "tool", "name": "travel.book", "content": '{"name":"city"}'},
        ]
        before = copy.deepcopy((messages, target, tools))
        renamed, answer, schemas = self.rename.transform(messages, target, tools)
        expected = self.rename.action(self.call)
        self.assertEqual(renamed[2], answer)
        self.assertEqual(answer["tool_calls"][0]["function"], expected)
        self.assertEqual(renamed[3]["name"], expected["name"])
        self.assertEqual(renamed[3]["content"], messages[3]["content"])
        self.assertEqual(renamed[1], messages[1])
        self.assertEqual(before, (messages, target, tools))
        self.assertIn(self.rename.apps["travel"], renamed[0]["content"])
        spec = schemas[0]["function"]
        self.assertEqual(spec["description"], self.spec["description"])
        props = spec["parameters"]["properties"]
        keys = self.rename.parameters["travel.book"]
        self.assertEqual(props[keys["city"]]["enum"], ["city", "travel.book"])
        self.assertEqual(
            expected["arguments"][keys["people"]], [{keys["name"]: "city"}]
        )
        native = "<tool_call>\n<function=" + expected["name"] + ">\n"
        for key, value in expected["arguments"].items():
            native += (
                "<parameter="
                + key
                + ">"
                + (value if isinstance(value, str) else json.dumps(value))
                + "</parameter>\n"
            )
        native += "</function>\n</tool_call>"
        parsed, _ = parse_native_plan(
            native, {s["function"]["name"]: s["function"] for s in schemas}
        )
        self.assertEqual(parsed, [expected])

    def test_missing_information_referents_and_determinism(self):
        call = {
            "name": "sys.ask_missing_info",
            "arguments": {"tool_name": "travel.book", "params": ["city"]},
        }
        result = self.rename.action(call)
        self.assertEqual(result["name"], call["name"])
        self.assertEqual(
            result["arguments"],
            {
                "tool_name": self.rename.tools["travel.book"],
                "params": [self.rename.parameters["travel.book"]["city"]],
            },
        )
        self.assertEqual(self.rename.tools, RenameCatalog(self.catalog).tools)
        with self.assertRaises(ValueError):
            self.rename.action({"name": "missing", "arguments": {}})


class GatesTest(unittest.TestCase):
    def test_s1_chunks_require_complete_fixed_panel_and_matching_provenance(self):
        rows = [
            {
                "id": f"{i}:{panel}",
                "source_id": str(i),
                "source_panel": "H150",
                "panel": panel,
                "step": 0,
                "terminal": False,
                "gold_empty": False,
                "timed_out": False,
                "tool_correct": True,
                "exact_call": i == 0,
            }
            for i in range(3)
            for panel in ("ORIG", "RN")
        ]
        rows.append({**rows[0], "panel": "CAL", "id": "cal"})
        ordered = ordered_records(rows)
        self.assertEqual(len(ordered), 6)
        with self.assertRaises(ValueError):
            select_chunk(ordered, 2, 2)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prepared = root / "prepared"
            prepared.mkdir()
            (prepared / "pairs.jsonl").write_text(
                "".join(json.dumps(r) + "\n" for r in rows)
            )
            (prepared / "report.json").write_text(
                json.dumps(
                    {
                        "pairs_sha256": digest(prepared / "pairs.jsonl"),
                    }
                )
            )
            folders = []
            for i in range(2):
                folder = root / str(i)
                folder.mkdir()
                plan = {
                    "prepared_report_sha256": digest(prepared / "report.json"),
                    "model_export_sha256": "model",
                    "source_sha256": "scorer",
                    "precision": "fp16",
                    "chunk_count": 2,
                    "chunk_index": i,
                    "context_limit": 16384,
                    "step_seconds": 30,
                    "max_tokens": 256,
                }
                (folder / "plan.json").write_text(json.dumps(plan))
                (folder / "steps.jsonl").write_text(
                    "".join(json.dumps(r) + "\n" for r in select_chunk(ordered, i, 2))
                )
                (folder / "report.json").write_text(
                    json.dumps(
                        {
                            "scope": "full-chunk",
                            "plan_sha256": digest(folder / "plan.json"),
                            "steps_sha256": digest(folder / "steps.jsonl"),
                        }
                    )
                )
                folders.append(folder)
            with self.assertRaises(ValueError):
                combine(prepared, folders[:1], root / "missing.json")
            with self.assertRaises(ValueError):
                combine(prepared, [folders[0], folders[0]], root / "duplicate.json")
            result = combine(prepared, folders[::-1], root / "aggregate.json")
            self.assertEqual(result["summary"]["RN"]["steps"], 3)
            self.assertEqual(result["summary"]["ORIG"]["tool_accuracy"], 100)
            changed_plan = json.loads((folders[0] / "plan.json").read_text())
            changed_plan["weight_receipt"] = {"variant": "a050"}
            (folders[0] / "plan.json").write_text(json.dumps(changed_plan))
            changed_report = json.loads((folders[0] / "report.json").read_text())
            changed_report["plan_sha256"] = digest(folders[0] / "plan.json")
            (folders[0] / "report.json").write_text(json.dumps(changed_report))
            with self.assertRaisesRegex(ValueError, "candidate weight provenance"):
                combine(prepared, folders, root / "mixed-weights.json")
            (folders[0] / "steps.jsonl").write_text("")
            with self.assertRaises(ValueError):
                combine(prepared, folders, root / "tampered.json")

    def test_s2_counts_actual_calls_and_rejects_changed_slice(self):
        calls = [
            [],
            [{"name": "new.lookup", "arguments": {}}],
            [{"name": "sys.ask_missing_info", "arguments": {}}],
        ]
        predictions = [{"id": str(i), "tool_calls": c} for i, c in enumerate(calls)]
        traces = [
            {
                "id": str(i),
                "trace": [{"executed": c} for c in group],
                "timed_out": i == 0,
                "execution_error": False,
            }
            for i, group in enumerate(calls)
        ]
        traces[1]["trace"].append({"validation_error": "rejected", "not_executed": {}})
        inputs = [
            {"id": str(i), "context": {"installed_apps": apps}}
            for i, apps in enumerate((["new"], ["new"], ["known"]))
        ]
        ids = ["0", "1", "2"]
        result = s2_metrics(predictions, traces, inputs, {"known"}, ids)
        self.assertEqual(result["empty"], 1)
        self.assertEqual(result["ask_samples"], 1)
        self.assertEqual(result["schema_rejections"], 1)
        self.assertEqual(result["timeouts"], 1)
        self.assertEqual(result["unseen_tool_call_rate"], 1 / 3)
        self.assertEqual(result["unseen_input_tool_call_rate"], 1 / 2)
        self.assertTrue(s2_gate(result, result)["passed"])
        self.assertEqual(
            result, s2_metrics(predictions[::-1], traces, inputs[::-1], {"known"}, ids)
        )
        self.assertTrue(s2_gate(result, {**result, "empty": 2})["passed"])
        for metric, margin in (("empty", 6), ("timeouts", 4), ("schema_rejections", 2)):
            with self.subTest(metric=metric):
                self.assertTrue(
                    s2_gate(result, {**result, metric: result[metric] + margin})[
                        "passed"
                    ]
                )
                self.assertFalse(
                    s2_gate(result, {**result, metric: result[metric] + margin + 1})[
                        "passed"
                    ]
                )
        self.assertFalse(s2_gate(result, {**result, "execution_errors": 1})["passed"])
        with self.assertRaises(ValueError):
            s2_gate(result, {**result, "ids_sha256": "other"})
        with self.assertRaises(ValueError):
            s2_metrics(predictions[:-1], traces, inputs, {"known"}, ids)
        invented = copy.deepcopy(predictions)
        invented[0]["tool_calls"] = calls[1]
        with self.assertRaises(ValueError):
            s2_metrics(invented, traces, inputs, {"known"}, ids)
        traces[0].update(
            watchdog_fired=True,
            actual_calls_complete=True,
            state_hash_known=True,
        )
        journal = s2_metrics(invented, traces, inputs, {"known"}, ids)
        self.assertEqual(journal["empty"], 0)
        self.assertEqual(journal["unavailable_generation_traces"], 1)
        self.assertTrue(journal["schema_rejections_are_lower_bound"])
        self.assertTrue(s2_gate(result, journal)["passed"])
        self.assertFalse(s2_gate(result, journal)["schema_observation_complete"])

    def test_scorer_counts_timeouts_as_errors_and_excludes_terminal_from_call_rate(
        self,
    ):
        target = {"name": "travel.book", "arguments": {"city": "Paris"}}
        row = {
            "expected_calls": [target],
            "catalog": {
                "travel.book": {
                    "parameters": {
                        "type": "object",
                        "properties": {"city": {"type": "string"}},
                    }
                }
            },
        }
        text = "<tool_call>\n<function=travel.book>\n<parameter=city>Paris</parameter>\n</function>\n</tool_call>"
        result = assess(row, text, complete=True, timed_out=False)
        self.assertTrue(result["tool_correct"] and result["exact_call"])
        self.assertFalse(assess(row, text, complete=True, timed_out=True)["exact_call"])
        invalid = text.replace("Paris</parameter>", "Paris</wrong>")
        self.assertTrue(
            assess(row, invalid, complete=True, timed_out=False)["tool_correct"]
        )
        self.assertFalse(
            assess(row, invalid, complete=True, timed_out=False)["exact_call"]
        )
        rows = [
            {"panel": "ORIG", "terminal": False, "timed_out": False, **result},
            {
                "panel": "ORIG",
                "terminal": True,
                "timed_out": False,
                "tool_correct": False,
                "exact_call": False,
            },
        ]
        self.assertEqual(summarize(rows)["ORIG"]["exact_call_accuracy"], 100)

    def test_slice_is_order_invariant_and_ignores_predictions(self):
        rows = [
            {
                "id": str(i),
                "context": {"installed_apps": ["novel" if i < 140 else "known"]},
            }
            for i in range(250)
        ]
        selected = public_slice(rows, {"known"})
        mutated = [{**r, "prediction": {"bad": True}} for r in reversed(rows)]
        self.assertEqual(selected, public_slice(mutated, {"known"}))
        self.assertEqual(len(selected["ids"]), 160)
        self.assertEqual(sum(int(i) < 140 for i in selected["ids"]), 110)
        with self.assertRaises(ValueError):
            public_slice(rows + [rows[0]], {"known"})

    def test_threshold_respects_empty_limit_and_probability_ties(self):
        rows = [
            {
                "source_id": str(i),
                "step": 0,
                "panel": "ORIG",
                "gold_empty": i < 3,
                "p_eos": 0.9 if i < 3 else 0.6,
            }
            for i in range(300)
        ]
        result = calibrate_eos(rows)
        self.assertEqual(result["false_forced_empty_limit"], 2)
        self.assertEqual(result["false_forced_empty"], 0)
        self.assertEqual(result["tau"], math.nextafter(0.9, -math.inf))
        self.assertEqual(result["actionable_call_decisions"], 297)
        rows[0]["timed_out"] = True
        with self.assertRaises(ValueError):
            calibrate_eos(rows)

    def test_gate_requires_gain_without_orig_regression(self):
        control = {
            p: {"tool_accuracy": 50.0, "exact_call_accuracy": 40.0}
            for p in ("ORIG", "RN")
        }
        candidate = copy.deepcopy(control)
        candidate["RN"]["tool_accuracy"] += 2
        self.assertTrue(s1_gate(control, candidate)["passed"])
        candidate["ORIG"]["exact_call_accuracy"] -= 1.01
        self.assertFalse(s1_gate(control, candidate)["passed"])
