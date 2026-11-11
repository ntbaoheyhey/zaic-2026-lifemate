import importlib.util
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v20_g0_cuda import (
    align_adapter_inputs,
    assistant_logits,
    exact_action,
    loss_positions,
    module_names,
)
from v20_train_core import (
    all_assistant_labels,
    compact_json_template,
    cosine_lr,
    g0_verdict,
    ranked_sources,
    render_trajectory,
)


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
    def test_current_objective_keeps_context_causal_targets_and_fixed_teacher_metric(self):
        messages = [
            {"role": "user", "content": "past request"},
            {"role": "assistant", "content": "past reply"},
            {"role": "user", "content": "current request"},
            {"role": "assistant", "content": "call"},
            {"role": "tool", "content": "observation"},
            {"role": "assistant", "content": ""},
        ]
        original = render_trajectory(messages, [], Tokenizer())
        current = render_trajectory(messages, [], Tokenizer(), supervision="current")
        self.assertEqual(original["input_ids"], current["input_ids"])
        self.assertEqual(original["spans"], current["spans"])
        self.assertEqual(original["text"], current["text"])
        for span in current["spans"]:
            start, end = span["start"], span["end"]
            expected = (
                [-100] * (end - start)
                if span["message_index"] < 2
                else original["labels"][start:end]
            )
            self.assertEqual(current["labels"][start:end], expected)
        self.assertEqual(all_assistant_labels(current), original["labels"])
        self.assertEqual(
            "".join(chr(x) for x in current["labels"] if x != -100), "call~~"
        )
        with self.assertRaisesRegex(ValueError, "objective"):
            render_trajectory(messages, [], Tokenizer(), supervision="typo")

    def test_compact_json_retains_unicode_strings_and_nested_schema_semantics(self):
        import json

        from transformers.utils.chat_template_utils import _compile_jinja_template

        template = "{{ tool | tojson }}"
        value = {
            "description": "Tên và khoảng trắng vẫn giữ nguyên",
            "parameters": {"enum": ["a b", "c, d"], "required": ["x"]},
        }
        compact = compact_json_template(template)
        output = _compile_jinja_template(compact).render(tool=value)
        self.assertEqual(json.loads(output), value)
        self.assertLess(len(output), len(json.dumps(value, ensure_ascii=False)))
        with self.assertRaisesRegex(ValueError, "uncompacted"):
            compact_json_template(compact)

    @unittest.skipUnless(
        all(importlib.util.find_spec(name) for name in ("torch", "accelerate", "peft")),
        "Optional torch/Accelerate/PEFT runtime",
    )
    def test_lora_shard_boundary_alignment_preserves_outputs_and_gradients(self):
        import torch
        from accelerate.hooks import AlignDevicesHook, add_hook_to_module
        from peft import LoraConfig, get_peft_model

        if torch.cuda.is_available():
            remote = "cuda:0"
        elif torch.backends.mps.is_available():
            remote = "mps"
        else:
            self.skipTest("Requires a second device to reproduce the shard boundary")
        torch.manual_seed(2026)
        base = torch.nn.Linear(7, 11, bias=False)
        base.weight.requires_grad_(False)
        add_hook_to_module(base, AlignDevicesHook(execution_device="cpu"))
        model = get_peft_model(
            torch.nn.Sequential(base),
            LoraConfig(
                r=3,
                lora_alpha=3,
                target_modules=["0"],
                init_lora_weights=False,
            ),
        )
        layer = model.base_model.model[0]
        data = torch.randn(4, 7)
        remote_input = data.to(remote).requires_grad_()
        with self.assertRaises(RuntimeError):
            layer(remote_input)

        align_adapter_inputs(layer)
        actual = layer(remote_input)
        actual.square().mean().backward()

        reference_input = data.clone().requires_grad_()
        a = layer.lora_A["default"].weight
        b = layer.lora_B["default"].weight
        expected = torch.nn.functional.linear(reference_input, base.weight)
        expected = expected + torch.nn.functional.linear(
            torch.nn.functional.linear(reference_input, a), b
        ) * layer.scaling["default"]
        grads = torch.autograd.grad(expected.square().mean(), (reference_input, a, b))
        torch.testing.assert_close(actual, expected)
        for observed, reference in zip(
            (remote_input.grad.cpu(), a.grad, b.grad), grads, strict=True
        ):
            torch.testing.assert_close(observed, reference)
        self.assertGreater(float(b.grad.norm()), 0)

    @unittest.skipUnless(importlib.util.find_spec("torch"), "Optional torch runtime")
    def test_sparse_assistant_logits_and_gradients_match_dense_causal_loss(self):
        import torch
        from accelerate.utils import send_to_device

        class TinyModel(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.embedding = torch.nn.Embedding(17, 7)
                self.head = torch.nn.Linear(7, 17)

            def get_input_embeddings(self):
                return self.embedding

            def forward(self, input_ids, logits_to_keep, use_cache):
                # Model-parallel hooks move tensors to the embedding device.
                # Python indices must remain usable on the final hidden device.
                routed = send_to_device(logits_to_keep, "meta")
                hidden = self.embedding(input_ids)
                return SimpleNamespace(logits=self.head(hidden[:, routed, :]))

        torch.manual_seed(2026)
        model = TinyModel()
        row = {"input_ids": [2, 4, 6, 8, 10], "labels": [-100, 4, 6, -100, 10]}
        sparse, targets = assistant_logits(model, row)
        sparse_loss = torch.nn.functional.cross_entropy(sparse, targets)
        sparse_loss.backward()
        sparse_grads = [p.grad.clone() for p in model.parameters()]
        model.zero_grad()
        dense = model.head(model.embedding(torch.tensor(row["input_ids"][:-1])))
        dense_loss = torch.nn.functional.cross_entropy(
            dense, torch.tensor(row["labels"][1:]), ignore_index=-100
        )
        dense_loss.backward()
        torch.testing.assert_close(sparse_loss, dense_loss)
        for expected, p in zip(sparse_grads, model.parameters()):
            torch.testing.assert_close(expected, p.grad)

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
