import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v20_g0_cuda import exact_action, loss_positions, module_names
from v20_train_core import cosine_lr, g0_verdict, ranked_sources, render_trajectory


class Tokenizer:
    def apply_chat_template(self, messages, add_generation_prompt, **kwargs):
        text = "".join(
            f"<|im_start|>{m['role']}\n" + m.get("content", "") + "~\n"
            for m in messages
        )
        return text + ("<|im_start|>assistant\n" if add_generation_prompt else "")

    def encode(self, text, **kwargs):
        return [ord(c) for c in text]

    def decode(self, ids):
        return "<|im_end|>" if ids == [126] else "".join(chr(c) for c in ids)

    def convert_tokens_to_ids(self, text):
        return 126


class V20Tests(unittest.TestCase):
    def test_disjoint_assistant_targets_keep_causal_alignment(self):
        self.assertEqual(
            loss_positions([-100, 11, 12, -100, 15]), ([0, 1, 3], [11, 12, 15])
        )
        with self.assertRaises(ValueError):
            loss_positions([11, -100])

    def test_exact_action_uses_native_parser_and_requires_end_token(self):
        target = '<tool_call>{"name":"a.b","arguments":{"x":1}}</tool_call><|im_end|>'
        spaced = (
            '<tool_call> {"arguments": {"x": 1}, "name": "a.b"} </tool_call><|im_end|>'
        )
        self.assertTrue(exact_action(spaced, target, {}, "json"))
        self.assertFalse(
            exact_action(spaced.replace('"x": 1', '"x": 2'), target, {}, "json")
        )
        self.assertFalse(
            exact_action(spaced.removesuffix("<|im_end|>"), target, {}, "json")
        )

    def test_all_language_linears_include_recurrent_and_output_projections(self):
        names = [
            "model.language_model.layers.0.linear_attn.in_proj_qkv",
            "model.language_model.layers.31.mlp.down_proj",
            "lm_head",
            "model.visual.layers.0.q_proj",
            "model.visual.merger",
        ]
        self.assertEqual(set(module_names(names)), set(names[:3]))

    def test_all_assistant_spans_exclude_observations_and_include_end(self):
        messages = [
            {"role": "system", "content": "schema"},
            {"role": "user", "content": "request"},
            {"role": "assistant", "content": "call"},
            {"role": "tool", "content": "observation"},
            {"role": "assistant", "content": "final"},
        ]
        row = render_trajectory(messages, [], Tokenizer())
        targets = "".join(chr(x) for x in row["labels"] if x != -100)
        self.assertEqual(targets, "call~final~")
        self.assertEqual(len(row["spans"]), 2)
        with self.assertRaisesRegex(ValueError, "never truncate"):
            render_trajectory(messages, [], Tokenizer(), context_limit=20)

    def test_source_selection_is_stable_and_excludes_heldout(self):
        ids = [str(i) for i in range(200)]
        selected = ranked_sources(ids, ids[:30])
        self.assertEqual(selected, ranked_sources(reversed(ids), ids[:30]))
        self.assertFalse(set(selected) & set(ids[:30]))
        self.assertEqual(len(selected), 100)

    def test_fixed_gate_and_schedule(self):
        self.assertTrue(g0_verdict(95, 85))
        self.assertFalse(g0_verdict(94.99, 100))
        self.assertFalse(g0_verdict(100, 84.99))
        self.assertLess(cosine_lr(0, 100), 2e-4)
        self.assertEqual(cosine_lr(2, 100), 2e-4)
        self.assertEqual(cosine_lr(100, 100), 0)
