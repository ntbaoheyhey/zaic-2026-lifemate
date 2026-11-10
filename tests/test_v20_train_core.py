import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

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
