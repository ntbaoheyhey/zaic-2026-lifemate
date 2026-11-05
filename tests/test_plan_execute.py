import copy
import json
import unittest

from submission_entrypoint import runtime_config
from test_baseline import CATALOG, FakeEnv, ScriptedBackend, item

from lifemate.plan_execute import (
    PlanError,
    build_messages,
    parse_plan,
    resolve,
    run_agent,
)
from lifemate.pipeline import run_sample


def step(ident, tool, **arguments):
    return {"id": ident, "tool": tool, "arguments": arguments}


def program(*steps, complete=True):
    return json.dumps({"steps": list(steps), "complete": complete})


def ref(source="r", path=None, **kwargs):
    return {"$ref": source, "path": path or [], **kwargs}


class PlanExecuteTests(unittest.TestCase):
    def setUp(self):
        self.catalog = copy.deepcopy(CATALOG)
        self.catalog["light.set"]["parameters"]["properties"]["id"]["x-ref"] = (
            "light.devices"
        )
        self.allowed = set(self.catalog)

    def test_read_result_is_bound_to_write_without_a_second_llm_turn(self):
        backend = ScriptedBackend(
            [
                program(
                    step("r", "light.list"),
                    step(
                        "w", "light.set", id=ref(path=["devices", 0, "id"]), power="on"
                    ),
                )
            ]
        )
        prediction, trace = run_agent(item(), self.catalog, FakeEnv(), backend)
        self.assertEqual(
            prediction["tool_calls"],
            [
                {"name": "light.list", "arguments": {}},
                {"name": "light.set", "arguments": {"id": "l1", "power": "on"}},
            ],
        )
        self.assertEqual(prediction["state_hash"], "on")
        self.assertEqual(trace["stop_reason"], "plan_complete")
        self.assertEqual(len(backend.messages), 1)
        self.assertEqual(
            trace["trace"][0]["steps"][1]["bindings"][0]["argument_path"], ["id"]
        )

    def test_unique_record_binding_retains_type_and_original_observation(self):
        results = {
            "r": {
                "items": [
                    {"name": "Lan", "phone": "0123"},
                    {"name": "An", "phone": "0456"},
                ]
            }
        }
        before = copy.deepcopy(results)
        value = ref(
            path=["items"],
            select={"path": ["name"], "equals": "Lan"},
            value_path=["phone"],
        )
        bindings = []
        self.assertEqual(resolve(value, results, bindings), "0123")
        self.assertEqual(results, before)
        self.assertEqual(len(bindings), 1)

    def test_missing_and_ambiguous_selection_never_guess_first_record(self):
        value = ref(
            path=["items"],
            select={"path": ["name"], "equals": "Lan"},
            value_path=["phone"],
        )
        for rows in ([], [{"name": "An"}], [{"name": "Lan"}, {"name": "Lan"}]):
            with (
                self.subTest(rows=rows),
                self.assertRaisesRegex(PlanError, "ambiguous"),
            ):
                resolve(value, {"r": {"items": rows}}, [])

    def test_scalar_selection_is_type_strict(self):
        value = ref(path=["items"], select={"path": ["id"], "equals": 1})
        with self.assertRaises(PlanError):
            resolve(value, {"r": {"items": [{"id": True}]}}, [])

    def test_invalid_full_program_does_not_execute_its_valid_first_step(self):
        bad = program(step("r", "light.list"), step("w", "unavailable.write"))
        backend = ScriptedBackend([bad])
        prediction, trace = run_agent(
            item(), self.catalog, FakeEnv(), backend, max_steps=1
        )
        self.assertEqual(prediction["tool_calls"], [])
        self.assertIn("validation_error", trace["trace"][0])

    def test_forward_cycle_duplicate_and_consumed_ids_rejected(self):
        programs = [
            program(step("w", "light.set", id=ref("r")), step("r", "light.list")),
            program(step("r", "light.set", id=ref("r"))),
            program(step("r", "light.list"), step("r", "light.list")),
        ]
        for text in programs:
            with self.subTest(text=text), self.assertRaises(PlanError):
                parse_plan(text, self.catalog, self.allowed)
        with self.assertRaises(PlanError):
            parse_plan(
                program(step("old", "light.list")), self.catalog, self.allowed, {"old"}
            )

    def test_strict_json_and_schema_reject_duplicate_nonfinite_unknown_keys(self):
        bad = [
            '{"steps":[],"complete":true,"complete":false}',
            '{"steps":[],"complete":NaN}',
            '{"steps":[{"id":"a","tool":"light.set","arguments":{"id":1e999}}],"complete":true}',
            '{"steps":[],"complete":1}',
            '{"steps":[],"complete":false}',
            '```json\n{"steps":[],"complete":true}\n```',
            program(step("a", "light.list", unknown=1)),
            program(
                step("a", "light.set", id={"$ref": "r", "path": [], "code": "evil"})
            ),
            program(step("a", "light.set", id=ref(path=[-1]))),
            program(step("a", "light.set", id=ref(path=[True]))),
        ]
        for text in bad:
            with self.subTest(text=text), self.assertRaises(PlanError):
                parse_plan(text, self.catalog, self.allowed)

    def test_empty_request_can_finish_without_a_call_or_extra_llm_turn(self):
        prediction, trace = run_agent(
            item(), self.catalog, FakeEnv(), ScriptedBackend([program()])
        )
        self.assertEqual(prediction["tool_calls"], [])
        self.assertEqual(trace["stop_reason"], "plan_complete")

    def test_replan_reuses_observation_and_does_not_reexecute_read(self):
        backend = ScriptedBackend(
            [
                program(step("r", "light.list"), complete=False),
                program(
                    step(
                        "w", "light.set", id=ref(path=["devices", 0, "id"]), power="on"
                    )
                ),
            ]
        )
        prediction, trace = run_agent(item(), self.catalog, FakeEnv(), backend)
        self.assertEqual(
            [x["name"] for x in prediction["tool_calls"]], ["light.list", "light.set"]
        )
        self.assertEqual(trace["successful_step_ids"], ["r", "w"])
        self.assertIn("CURRENT RESULTS", backend.messages[1][-1]["content"])

    def test_missing_binding_preserves_read_and_allows_a_new_suffix(self):
        backend = ScriptedBackend(
            [
                program(
                    step("r", "light.list"),
                    step("w", "light.set", id=ref(path=["missing"])),
                ),
                program(),
            ]
        )
        prediction, trace = run_agent(item(), self.catalog, FakeEnv(), backend)
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertTrue(trace["trace"][0]["steps"][1]["not_executed"])
        self.assertEqual(trace["successful_step_ids"], ["r"])

    def test_failure_or_done_false_stops_dependent_execution(self):
        for result in ({"ok": False}, {"ok": True, "done": False}, {"ok": "true"}):

            class Env(FakeEnv):
                def call(self, name, arguments):
                    super().call(name, arguments)
                    return result

            backend = ScriptedBackend(
                [program(step("r", "light.list"), step("w", "light.set", id="l1"))]
            )
            prediction, trace = run_agent(
                item(), self.catalog, Env(), backend, max_steps=1
            )
            self.assertEqual(len(prediction["tool_calls"]), 1)
            self.assertEqual(trace["successful_step_ids"], [])

    def test_unknown_id_literal_is_blocked_before_write(self):
        prediction, trace = run_agent(
            item(),
            self.catalog,
            FakeEnv(),
            ScriptedBackend(
                [program(step("w", "light.set", id="invented", power="on"))]
            ),
            max_steps=1,
        )
        self.assertEqual(prediction["tool_calls"], [])
        self.assertTrue(trace["trace"][0]["steps"][0]["not_executed"])

    def test_execution_error_preserves_actual_log_and_stops(self):
        class Env(FakeEnv):
            def call(self, name, args):
                super().call(name, args)
                raise RuntimeError("after actual call log append")

        prediction, trace = run_agent(
            item(),
            self.catalog,
            Env(),
            ScriptedBackend([program(step("r", "light.list"))]),
        )
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertEqual(trace["stop_reason"], "tool_error")

    def test_timeout_after_read_does_not_lose_calls(self):
        class Backend(ScriptedBackend):
            def complete(self, messages, **kwargs):
                if self.messages:
                    raise TimeoutError("synthetic")
                return super().complete(messages, **kwargs)

        prediction, trace = run_agent(
            item(),
            self.catalog,
            FakeEnv(),
            Backend([program(step("r", "light.list"), complete=False)]),
        )
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertTrue(trace["timed_out"])

    def test_length_stop_never_executes_even_if_json_parses(self):
        backend = ScriptedBackend([program(step("r", "light.list"))])
        backend.last_finish_reason = "length"
        prediction, _ = run_agent(item(), self.catalog, FakeEnv(), backend, max_steps=1)
        self.assertEqual(prediction["tool_calls"], [])

    def test_ask_is_last_and_actual_call_is_retained(self):
        ask = step("q", "sys.ask_missing_info", tool_name="light.set", params=["id"])
        with self.assertRaisesRegex(PlanError, "last"):
            parse_plan(
                program(ask, step("r", "light.list")), self.catalog, self.allowed
            )
        prediction, trace = run_agent(
            item(), self.catalog, FakeEnv(), ScriptedBackend([program(ask)])
        )
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertEqual(trace["stop_reason"], "ask_missing_info")

    def test_hidden_state_label_and_demo_are_not_in_planner_input(self):
        sample = item()
        sample.update(
            label="LABEL_SECRET",
            final_state="STATE_SECRET",
            demonstrations="DEMO_SECRET",
        )
        sample["context"]["installed_apps"]["light"]["private"] = "APP_SECRET"
        messages, _ = build_messages(sample, self.catalog)
        text = json.dumps(messages)
        for sentinel in ("LABEL_SECRET", "STATE_SECRET", "DEMO_SECRET", "APP_SECRET"):
            self.assertNotIn(sentinel, text)

    def test_packaged_config_accepts_architecture_but_not_native_options(self):
        self.assertEqual(
            runtime_config({"controller": "plan-execute"})["controller"], "plan-execute"
        )
        with self.assertRaises(ValueError):
            runtime_config({"controller": "plan-execute", "normalize_arguments": True})
        with self.assertRaisesRegex(ValueError, "native only"):
            run_sample(
                {},
                "train",
                ".",
                CATALOG,
                FakeEnv(),
                None,
                controller="plan-execute",
                fewshot_bank=object(),
            )

    def test_pipeline_routes_plan_controller_and_uses_one_existing_environment(self):
        row = {
            "id": "x",
            "audio": "x.wav",
            "audio_text": "Bật đèn",
            "history": [],
            "context": item()["context"],
        }
        env = FakeEnv()
        prediction, trace, _ = run_sample(
            row,
            "train",
            ".",
            self.catalog,
            env,
            ScriptedBackend([program(step("r", "light.list"))]),
            controller="plan-execute",
        )
        self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
        self.assertEqual(trace["controller"], "plan-execute")
        self.assertFalse(trace["execution_error"])


if __name__ == "__main__":
    unittest.main()
