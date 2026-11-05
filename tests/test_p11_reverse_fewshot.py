import copy
import time
import unittest
from types import SimpleNamespace

from p11_reverse_fewshot import ReverseBackend

from lifemate.fewshot import FewShotBackend, inject


class Tokenizer:
    def apply_chat_template(self, messages, **kwargs):
        return [0] * sum(len(m.get("content", "")) + 10 for m in messages)


class Backend:
    tokenizer = Tokenizer()
    context_limit = 16384

    def __init__(self):
        self.received = []

    def complete(self, messages, **kwargs):
        self.received.append(copy.deepcopy(messages))
        return "reply"


def examples():
    return [
        {
            "id": name,
            "messages": [
                {"role": "user", "content": name},
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "call0",
                            "type": "function",
                            "function": {"name": "alarm.list", "arguments": {}},
                        }
                    ],
                },
                {
                    "role": "tool",
                    "content": "[]",
                    "name": "alarm.list",
                    "tool_call_id": "call0",
                },
            ],
        }
        for name in ["nearest", "second", "third"]
    ]


class ReverseTests(unittest.TestCase):
    def setUp(self):
        self.rows = examples()
        self.bank = SimpleNamespace(candidates=lambda *args: self.rows, pin={})
        self.messages = [
            {"role": "system", "content": "Current context"},
            {"role": "user", "content": "Real request"},
        ]

    def wrapper(self, kind, backend=None, token_budget=2048):
        return kind(
            backend or Backend(),
            self.bank,
            {},
            source_id="query",
            token_budget=token_budget,
        )

    def run_turn(self, wrapper, messages=None):
        return wrapper.complete(
            self.messages if messages is None else messages,
            256,
            time.monotonic() + 10,
            tools=[{"function": {"name": "alarm.list"}}],
        )

    def test_same_selection_and_tokens_only_render_order_changes(self):
        original = copy.deepcopy((self.messages, self.rows))
        control, candidate = self.wrapper(FewShotBackend), self.wrapper(ReverseBackend)
        self.run_turn(control)
        self.assertEqual(self.run_turn(candidate), "reply")
        turn = candidate.turns[0]
        self.assertEqual({key: turn[key] for key in control.turns[0]}, control.turns[0])
        self.assertEqual(turn["rendered_source_ids"], ["third", "second", "nearest"])
        self.assertEqual(
            candidate.backend.received[0], inject(self.messages, self.rows[::-1])
        )
        self.assertEqual((self.messages, self.rows), original)
        sent = candidate.backend.received[0]
        ids = [c["id"] for m in sent for c in m.get("tool_calls", [])]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids, [m["tool_call_id"] for m in sent if m["role"] == "tool"])

    def test_context_truncates_original_priority_before_reversing(self):
        control, candidate = self.wrapper(FewShotBackend), self.wrapper(ReverseBackend)
        self.run_turn(control)
        self.run_turn(candidate)
        messages = [*self.messages, {"role": "assistant", "content": "x" * 30}]
        limit = control.token_count(inject(messages, self.rows[:2]), []) + 256
        control.backend.context_limit = candidate.backend.context_limit = limit
        self.run_turn(control, messages)
        self.run_turn(candidate, messages)
        self.assertEqual(control.turns[-1]["source_ids"], ["nearest", "second"])
        self.assertEqual(candidate.turns[-1]["source_ids"], ["nearest", "second"])
        self.assertEqual(
            candidate.turns[-1]["rendered_source_ids"], ["second", "nearest"]
        )
        self.assertEqual(
            candidate.backend.received[-1], inject(messages, self.rows[:2][::-1])
        )
        self.assertEqual(
            [r["id"] for r in candidate.selected], ["nearest", "second", "third"]
        )

    def test_no_demos_passes_real_input_unchanged_once(self):
        candidate = self.wrapper(ReverseBackend, token_budget=1)
        self.run_turn(candidate)
        self.assertEqual(candidate.backend.received, [self.messages])
        self.assertEqual(candidate.turns[-1]["rendered_source_ids"], [])

    def test_token_drift_rejected_before_generation_and_backend_restored(self):
        class OrderSensitive(Tokenizer):
            def apply_chat_template(self, messages, **kwargs):
                tokens = super().apply_chat_template(messages, **kwargs)
                if messages[1]["content"] == "third":
                    tokens.append(0)
                return tokens

        backend = Backend()
        backend.tokenizer = OrderSensitive()
        candidate = self.wrapper(ReverseBackend, backend)
        with self.assertRaisesRegex(ValueError, "token count"):
            self.run_turn(candidate)
        self.assertIs(candidate.backend, backend)
        self.assertEqual(backend.received, [])


if __name__ == "__main__":
    unittest.main()
