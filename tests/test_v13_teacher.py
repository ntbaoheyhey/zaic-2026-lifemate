import copy
import json
import unittest

from test_baseline import CATALOG, FakeEnv, item
from v13_teacher import (
    canonical,
    initial_read_observations,
    parse_calls,
    parse_tasks,
    seed_for,
    solve,
    solver_messages,
    verify_solutions,
)
from v13_teacher_metrics import (
    generation_boundaries,
    multi_record_bindings,
    semantic_signature,
)
from v13_teacher_report import complete_slots


def wrapped(name, **arguments):
    return (
        "<tool_call>"
        + canonical({"name": name, "arguments": arguments})
        + "</tool_call>"
    )


class Backend:
    def __init__(self, replies):
        self.replies = list(replies)
        self.messages = []
        self.seeds = []

    def reset(self, seed):
        self.seeds.append(seed)
        self.position = 0

    def complete(self, messages, tools, max_tokens):
        self.messages.append(copy.deepcopy(messages))
        reply = self.replies[self.position]
        self.position += 1
        return reply


class TeacherPilotTests(unittest.TestCase):
    def test_report_requires_exact_fixed_denominator_without_replacements(self):
        sources = [{"id": f"s{i}"} for i in range(50)]
        rows = [{"id": f"s{i}:{variant}"} for i in range(50) for variant in (0, 1)]
        self.assertEqual(len(complete_slots(rows, sources)), 100)
        for invalid in (rows[:-1], rows[::-1], rows[:-1] + rows[:1]):
            with self.assertRaises(ValueError):
                complete_slots(invalid, sources)

    def test_builder_never_sees_post_write_observations(self):
        catalog = {"read": {"kind": "read"}, "write": {"kind": "write"}}
        steps = [
            {"action": {"name": name}, "result": {"ok": True, "data": index}}
            for index, name in enumerate(["read", "write", "read"])
        ]
        self.assertEqual(initial_read_observations(steps, catalog), steps[:1])

    def test_semantic_novelty_excludes_text_and_order_only_changes(self):
        catalog = {
            "notes.write": {
                "parameters": {
                    "properties": {
                        "text": {"type": "string"},
                        "amount": {"type": "number"},
                    }
                }
            }
        }
        a = [{"name": "notes.write", "arguments": {"text": "first", "amount": 2}}]
        b = [{"name": "notes.write", "arguments": {"text": "paraphrase", "amount": 2}}]
        self.assertEqual(semantic_signature(a, catalog), semantic_signature(b, catalog))
        b[0]["arguments"]["amount"] = 3
        self.assertNotEqual(
            semantic_signature(a, catalog), semantic_signature(b, catalog)
        )

    def test_binding_requires_prior_read_and_unique_request_identity(self):
        catalog = {
            "notes.list": {"kind": "read"},
            "notes.delete": {
                "parameters": {"properties": {"id": {"x-ref": "notes.items"}}}
            },
        }
        steps = [
            {
                "action": {"name": "notes.list", "arguments": {}},
                "result": {
                    "ok": True,
                    "items": [
                        {"id": "n1", "title": "Plan"},
                        {"id": "n2", "title": "Budget"},
                    ],
                },
            },
            {
                "action": {"name": "notes.delete", "arguments": {"id": "n2"}},
                "result": {"ok": True},
            },
        ]
        self.assertEqual(len(multi_record_bindings("Delete Budget", steps, catalog)), 1)
        self.assertEqual(
            multi_record_bindings("Delete Plan or Budget", steps, catalog), []
        )
        self.assertEqual(
            multi_record_bindings("Delete Budget", steps[::-1], catalog), []
        )
        self.assertEqual(
            multi_record_bindings(
                "Delete Budget", steps, catalog, generation_indices=[0, 0]
            ),
            [],
        )
        self.assertEqual(
            len(
                multi_record_bindings(
                    "Delete Budget", steps, catalog, generation_indices=[0, 1]
                )
            ),
            1,
        )

    def test_generation_boundaries_preserve_batches_and_reject_misalignment(self):
        calls = [
            {"name": "light.list", "arguments": {}},
            {"name": "light.set", "arguments": {"id": "l1", "power": "on"}},
        ]
        solution = {
            "actual_calls": calls,
            "observations": [{"action": call} for call in calls],
            "generations": [
                wrapped("light.list") + wrapped("light.set", id="l1", power="on"),
                "Done",
            ],
        }
        self.assertEqual(generation_boundaries(solution), [0, 0])
        solution["actual_calls"] = calls[:1]
        with self.assertRaises(ValueError):
            generation_boundaries(solution)

    def test_current_gold_and_builder_context_never_enter_solver(self):
        visible = item()
        visible.update(
            request="ORIGINAL_SECRET",
            label="GOLD_SECRET",
            rationale="BUILDER_SECRET",
            final_state="STATE_SECRET",
        )
        messages = solver_messages(visible, "Yêu cầu mới")
        encoded = json.dumps(messages, ensure_ascii=False)
        for sentinel in (
            "ORIGINAL_SECRET",
            "GOLD_SECRET",
            "BUILDER_SECRET",
            "STATE_SECRET",
        ):
            self.assertNotIn(sentinel, encoded)
        self.assertIn("Yêu cầu mới", encoded)

    def test_independent_solvers_observe_initial_state_and_replay(self):
        backend = Backend(
            [
                wrapped("light.list"),
                wrapped("light.set", id="l1", power="on"),
                "Đã bật đèn.",
            ]
        )
        env_a, env_b = FakeEnv(), FakeEnv()
        a = solve(
            item(), "Bật đèn", CATALOG, backend, env_a, seed_for("source", 0, "A")
        )
        b = solve(
            item(), "Bật đèn", CATALOG, backend, env_b, seed_for("source", 0, "B")
        )
        self.assertTrue(a["ok"] and b["ok"])
        self.assertEqual(a["observations"][0]["result"]["devices"][0]["power"], "off")
        self.assertEqual(b["observations"][0]["result"]["devices"][0]["power"], "off")
        self.assertNotEqual(backend.seeds[0], backend.seeds[1])
        self.assertEqual(backend.messages[0], backend.messages[3])
        verdict = verify_solutions(a, b, FakeEnv)
        self.assertTrue(verdict["self_consistency_pass"])
        self.assertEqual(len(verdict["replays"]), 2)
        b["state_hash"] = "fabricated"
        self.assertFalse(verify_solutions(a, b, FakeEnv)["self_consistency_pass"])

    def test_invalid_protocol_is_failed_without_repair(self):
        cases = [
            "",
            "<tool_call>{bad}</tool_call>",
            '<tool_call>{"name":"light.list","arguments":"{}"}</tool_call>',
            '<tool_call>{"name":"light.list","arguments":{}}</tool_call> extra',
            "<tool_call><function=light.list></function></tool_call>",
            '{"name":"light.list","arguments":{}}',
            "<tool_call>{}",
        ]
        for text in cases:
            with (
                self.subTest(text=text),
                self.assertRaises((ValueError, json.JSONDecodeError)),
            ):
                parse_calls(text)
        self.assertEqual(
            parse_calls(wrapped("light.list")),
            [{"name": "light.list", "arguments": {}}],
        )

    def test_unavailable_or_invalid_tool_never_executes(self):
        for text in (wrapped("hidden.tool"), wrapped("light.set", power="on")):
            env = FakeEnv()
            result = solve(item(), "request", CATALOG, Backend([text]), env, 1)
            self.assertFalse(result["ok"])
            self.assertEqual(env.get_tool_calls(), [])

    def test_exhaustion_and_malformed_builder_are_not_successes(self):
        backend = Backend([wrapped("light.list")] * 20)
        result = solve(item(), "request", CATALOG, backend, FakeEnv(), 1)
        self.assertFalse(result["ok"])
        self.assertEqual(len(result["actual_calls"]), 10)
        for tasks in (
            [],
            [{"request": "a", "rationale": "x"}],
            [{"request": "a", "rationale": "x"}] * 2,
        ):
            with self.assertRaises(ValueError):
                parse_tasks(json.dumps(tasks))

    def test_seed_identity_is_stable_and_pass_specific(self):
        seeds = {
            seed_for("s", v, role) for v in (0, 1) for role in ("builder", "A", "B")
        }
        self.assertEqual(len(seeds), 6)
        self.assertEqual(seed_for("s", 0, "A"), seed_for("s", 0, "A"))


if __name__ == "__main__":
    unittest.main()
