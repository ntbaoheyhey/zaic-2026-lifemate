import copy
import json
import unittest

from build_trajectories import step_examples
from test_baseline import CATALOG, FakeEnv, item
from test_fewshot_training import CountingTokenizer
from test_native_agent import NativeBackend, xml

from lifemate.native_agent import run_agent
from lifemate.prompt_render import assert_render_parity, render_chat, render_pair


class RenderContractTests(unittest.TestCase):
    def test_actual_controller_prefix_matches_each_training_step(self):
        request = item()
        request["history"] = [{"role": "user", "text": "Đèn phòng khách"}]
        actions = [
            {"name": "light.list", "arguments": {}},
            {"name": "light.set", "arguments": {"id": "l1", "power": "on"}},
        ]
        replay = FakeEnv()
        steps = [
            {"action": a, "result": replay.call(a["name"], a["arguments"])}
            for a in actions
        ]
        trajectory = {"id": "synthetic", "item": request, "steps": steps}
        tokenizer = CountingTokenizer()
        expected = list(step_examples(trajectory, CATALOG, "native", tokenizer))
        backend = NativeBackend(
            [*(xml(a["name"], **a["arguments"]) for a in actions), ""]
        )
        run_agent(request, CATALOG, FakeEnv(), backend)
        self.assertEqual(len(backend.messages), len(expected))
        for i, (messages, tools) in enumerate(
            zip(backend.messages, backend.tools, strict=True)
        ):
            actual = render_chat(tokenizer, messages, tools=tools)
            self.assertEqual(expected[i]["prompt"].encode(), actual.encode())
            self.assertEqual(
                tokenizer.encode(actual),
                render_chat(tokenizer, messages, tools=tools, tokenize=True),
            )

    def test_mutated_contract_fields_fail_closed(self):
        tokenizer = CountingTokenizer()
        messages = [
            {"role": "system", "content": "Không đoán"},
            {"role": "user", "content": "Lưu"},
        ]
        target = {"role": "assistant", "content": "Xong"}
        expected = render_pair(messages, target, None, tokenizer)
        assert_render_parity(expected, copy.deepcopy(expected))
        for key in expected:
            changed = copy.deepcopy(expected)
            changed[key] += " " if isinstance(changed[key], str) else 1
            with self.assertRaisesRegex(ValueError, key):
                assert_render_parity(expected, changed)
        for role in ("system", "user"):
            changed = copy.deepcopy(messages)
            next(m for m in changed if m["role"] == role)["content"] += "!"
            with self.assertRaisesRegex(ValueError, "prompt"):
                assert_render_parity(
                    expected, render_pair(changed, target, None, tokenizer)
                )

    def test_context_boundary_never_truncates(self):
        tokenizer = CountingTokenizer()
        messages = [{"role": "user", "content": "a " * 100}]
        assistant = {"role": "assistant", "content": ""}
        pair = render_pair(messages, assistant, None, tokenizer)
        self.assertEqual(
            pair,
            render_pair(
                messages, assistant, None, tokenizer, context_limit=pair["total_tokens"]
            ),
        )
        with self.assertRaisesRegex(ValueError, "never truncate or drop"):
            render_pair(
                messages,
                assistant,
                None,
                tokenizer,
                context_limit=pair["total_tokens"] - 1,
            )

    def test_historical_multi_call_observation_order_and_stop_are_preserved(self):
        tokenizer = CountingTokenizer()
        calls = [
            {
                "id": f"call_0_{i}",
                "type": "function",
                "function": {"name": "notes.write", "arguments": {"text": str(i)}},
            }
            for i in range(2)
        ]
        messages = [
            {"role": "user", "content": "Lưu hai ghi chú"},
            {"role": "assistant", "content": "", "tool_calls": calls},
        ]
        messages += [
            {
                "role": "tool",
                "tool_call_id": c["id"],
                "name": "notes.write",
                "content": json.dumps({"ok": True, "id": i}),
            }
            for i, c in enumerate(calls)
        ]
        target = {"role": "assistant", "content": ""}
        pair = render_pair(messages, target, [], tokenizer)
        old_prompt = tokenizer.apply_chat_template(
            messages,
            tools=[],
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        old_full = tokenizer.apply_chat_template(
            [*messages, target],
            tools=[],
            tokenize=False,
            add_generation_prompt=False,
            enable_thinking=False,
        )
        self.assertEqual(pair["prompt"], old_prompt)
        self.assertEqual(pair["completion"], old_full[len(old_prompt) :])
        altered = [*messages[:-2], messages[-1], messages[-2]]
        with self.assertRaisesRegex(ValueError, "prompt"):
            assert_render_parity(pair, render_pair(altered, target, [], tokenizer))


if __name__ == "__main__":
    unittest.main()
