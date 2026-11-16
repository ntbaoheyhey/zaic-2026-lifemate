"""Causal transcript reuse and logit-only S1 metric contracts."""

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from v18_s1_v2 import (
    batches,
    linear_runtime,
    prepare_records,
    read_trajectories,
    score_batch,
    summarize,
    validate_authorization,
)


class LinearRuntimeTests(unittest.TestCase):
    def test_requested_fla_cannot_silently_fall_back(self):
        def kernel():
            pass

        def convolution():
            pass

        kernel.__module__ = "fla.ops.gated_delta_rule"
        convolution.__module__ = "fla_conv_runtime"
        layer = type("Qwen3_5GatedDeltaNet", (), {})()
        layer.chunk_gated_delta_rule = kernel
        layer.causal_conv1d_fn = convolution
        model = SimpleNamespace(modules=lambda: [layer])
        self.assertEqual(len(linear_runtime(model, "fla")["layers"]), 1)
        layer.causal_conv1d_fn = None
        with self.assertRaisesRegex(ValueError, "not active"):
            linear_runtime(model, "fla")
        self.assertIsNone(
            linear_runtime(model, "reference")["layers"][0]["causal_conv1d_fn"]
        )
        layer.causal_conv1d_fn = convolution
        kernel.__module__ = "transformers.reference"
        with self.assertRaisesRegex(ValueError, "not active"):
            linear_runtime(model, "fla")
        with self.assertRaisesRegex(ValueError, "not active"):
            linear_runtime(SimpleNamespace(modules=list), "fla")


class CharacterTokenizer:
    def encode(self, text, **kwargs):
        return [ord(c) for c in text]

    def __call__(self, text, **kwargs):
        return {
            "input_ids": self.encode(text),
            "offset_mapping": [(i, i + 1) for i in range(len(text))],
        }


def pairs():
    prefix = "system|tools|demos|user|assistant|"
    call = "<tool_call><function=addr.lookup>gold</function></tool_call>E"
    common = {
        "source_id": "a",
        "source_panel": "H150",
        "panel": "RN",
        "gold_empty": False,
    }
    following = prefix + call + "|tool_result|assistant|"
    return [
        {
            **common,
            "id": "a:0:RN",
            "step": 0,
            "terminal": False,
            "prompt": prefix,
            "completion": call,
            "prompt_tokens": len(prefix),
            "expected_calls": [{"name": "addr.lookup"}],
        },
        {
            **common,
            "id": "a:1:RN",
            "step": 1,
            "terminal": True,
            "prompt": following,
            "completion": "E",
            "prompt_tokens": len(following),
            "expected_calls": [],
        },
    ]


class TranscriptTests(unittest.TestCase):
    def test_prepared_transcripts_round_trip_without_dataset_id(self):
        original = pairs()
        for row in original:
            row["panel"] = "ORIG"
            row["id"] += ":original"
        records = prepare_records(original + pairs(), CharacterTokenizer())
        self.assertTrue(all("id" not in row for row in records))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trajectories.jsonl"

            def write(rows):
                path.write_text("\n".join(json.dumps(row) for row in rows) + "\n")

            write(records)
            self.assertEqual(read_trajectories(path), records)
            write(records + [records[0]])
            with self.assertRaisesRegex(ValueError, "Duplicate trajectory"):
                read_trajectories(path)
            write(records[:1])
            with self.assertRaisesRegex(ValueError, "matching ORIG/RN"):
                read_trajectories(path)

    def test_every_gold_prefix_is_exactly_reused(self):
        rows = pairs()
        record = prepare_records(rows, CharacterTokenizer())[0]
        self.assertEqual(record["input_ids"], list(map(ord, rows[-1]["prompt"] + "E")))
        self.assertEqual(
            record["calls"][0]["name_positions"],
            [len(rows[0]["prompt"]) + len("<tool_call><function=")],
        )
        self.assertEqual(record["calls"][1]["end"], len(record["input_ids"]))

    def test_rejects_changed_prefix_missing_step_duplicate_and_truncation(self):
        rows = pairs()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            prepare_records(rows + [rows[0]], CharacterTokenizer())
        with self.assertRaisesRegex(ValueError, "Missing trajectory"):
            prepare_records(rows[1:], CharacterTokenizer())
        rows[1]["prompt"] = "changed|" + rows[1]["prompt"]
        with self.assertRaisesRegex(ValueError, "cannot share"):
            prepare_records(rows, CharacterTokenizer())
        with self.assertRaisesRegex(ValueError, "never truncate"):
            prepare_records(pairs(), CharacterTokenizer(), context_limit=4)
        rows = pairs()
        rows[0]["prompt_tokens"] -= 1
        with self.assertRaisesRegex(ValueError, "boundary"):
            prepare_records(rows, CharacterTokenizer())

    def test_padding_budget_and_complete_coverage(self):
        records = [{"input_ids": list(range(n))} for n in (8, 3, 5, 4)]
        actual = list(batches(records, max_batch_tokens=10, max_batch_size=3))
        self.assertEqual([len(b) for b in actual], [2, 1, 1])
        self.assertEqual(sum(map(len, actual)), len(records))
        for batch in actual:
            self.assertLessEqual(
                max(len(r["input_ids"]) for r in batch) * len(batch), 10
            )
        with self.assertRaises(ValueError):
            list(batches(records, max_batch_tokens=7))

    def test_private_evaluation_scope(self):
        auth = {
            "gold_prefixes_authorized": True,
            "public_allowed": False,
            "training_allowed": False,
            "final_state_files_allowed": False,
            "source_count": 302,
            "purpose": "S1 evaluation only",
        }
        validate_authorization(auth)
        for name in ("public_allowed", "training_allowed", "final_state_files_allowed"):
            with self.assertRaises(ValueError):
                validate_authorization({**auth, name: True})

    def test_aggregation_excludes_terminal_and_weights_nll_by_tokens(self):
        base = {
            "gold_empty": False,
            "first": {"first_is_eos": False, "eos_vs_call_is_eos": False},
            "calls": [
                {
                    "terminal": False,
                    "target_tokens": 2,
                    "name_tokens": 1,
                    "name_tokens_correct": 1,
                    "teacher_forced_exact": True,
                    "nll_sum": 3,
                },
                {
                    "terminal": False,
                    "target_tokens": 1,
                    "name_tokens": 1,
                    "name_tokens_correct": 0,
                    "teacher_forced_exact": False,
                    "nll_sum": 6,
                },
                {"terminal": True, "target_tokens": 1, "nll_sum": 100},
            ],
        }
        result = summarize([{**base, "panel": p} for p in ("ORIG", "RN")])
        self.assertEqual(result["RN"]["mean_call_token_nll"], 3)
        self.assertEqual(result["RN"]["teacher_forced_exact_call_accuracy"], 50)
        self.assertEqual(result["RN"]["tool_name_first_token_accuracy"], 50)


class TinyForwardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import torch
            from transformers import Qwen3_5ForCausalLM, Qwen3_5TextConfig
        except ImportError as error:
            raise unittest.SkipTest(
                "Optional CPU torch/Transformers runtime required"
            ) from error
        if not hasattr(torch, "set_num_threads"):
            raise unittest.SkipTest("PyTorch is absent from this environment")
        torch.set_num_threads(1)
        torch.manual_seed(2026)
        config = Qwen3_5TextConfig(
            vocab_size=64,
            hidden_size=32,
            intermediate_size=64,
            num_hidden_layers=2,
            num_attention_heads=2,
            num_key_value_heads=2,
            head_dim=16,
            layer_types=["linear_attention", "full_attention"],
            linear_key_head_dim=8,
            linear_value_head_dim=8,
            linear_num_key_heads=2,
            linear_num_value_heads=2,
        )
        cls.model = Qwen3_5ForCausalLM(config).eval()

    def test_single_forward_matches_independent_causal_prefixes_and_padding(self):
        import torch

        records = [
            {
                "source_id": str(i),
                "source_panel": "H150",
                "panel": "ORIG",
                "gold_empty": False,
                "input_ids": ids,
                "calls": [
                    {
                        "id": f"{i}:0",
                        "step": 0,
                        "terminal": False,
                        "start": 2,
                        "end": len(ids) - 1,
                        "name_positions": [3],
                    },
                    {
                        "id": f"{i}:1",
                        "step": 1,
                        "terminal": True,
                        "start": len(ids) - 1,
                        "end": len(ids),
                        "name_positions": [],
                    },
                ],
            }
            for i, ids in enumerate(([1, 2, 3, 5, 8, 13, 21], [2, 3, 6, 9, 12]))
        ]
        for chunk in (1, 64):
            with (
                patch.object(
                    self.model,
                    "generate",
                    side_effect=AssertionError("Generation is forbidden"),
                ),
                patch.object(
                    self.model.model, "forward", wraps=self.model.model.forward
                ) as forward,
            ):
                got = score_batch(
                    self.model,
                    records,
                    eos_ids={60, 61},
                    call_token=62,
                    pad_token=0,
                    head_chunk=chunk,
                )
            self.assertEqual(forward.call_count, 1)
            for row, result in zip(records, got, strict=True):
                for target, measured in zip(row["calls"], result["calls"], strict=True):
                    losses, matches, name_matches = [], [], []
                    for p in range(target["start"], target["end"]):
                        with torch.inference_mode():
                            logits = (
                                self.model(
                                    torch.tensor([row["input_ids"][:p]]),
                                    use_cache=False,
                                )
                                .logits[0, -1]
                                .float()
                            )
                        matches.append(int(logits.argmax()) == row["input_ids"][p])
                        losses.append(
                            float(-logits.log_softmax(-1)[row["input_ids"][p]])
                        )
                        if p in target["name_positions"]:
                            name_matches.append(matches[-1])
                    self.assertEqual(measured["teacher_forced_exact"], all(matches))
                    self.assertEqual(measured["name_tokens_correct"], sum(name_matches))
                    self.assertAlmostEqual(measured["nll_sum"], sum(losses), places=5)
            alone = score_batch(
                self.model, records[:1], eos_ids={60, 61}, call_token=62, pad_token=0
            )
            self.assertEqual(
                got[0]["calls"][0]["teacher_forced_exact"],
                alone[0]["calls"][0]["teacher_forced_exact"],
            )
            self.assertAlmostEqual(
                got[0]["calls"][0]["nll_sum"], alone[0]["calls"][0]["nll_sum"], places=5
            )

    def test_exact_requires_every_token_and_eos_uses_probability_sum(self):
        import torch

        class ConstantDecoder(torch.nn.Module):
            def forward(self, input_ids, **kwargs):
                return SimpleNamespace(
                    last_hidden_state=torch.ones((*input_ids.shape, 1))
                )

        head = torch.nn.Linear(1, 4, bias=False)
        with torch.no_grad():
            head.weight.copy_(torch.tensor([[-9.0], [1.0], [1.0], [1.2]]))
        model = SimpleNamespace(
            model=ConstantDecoder(),
            get_input_embeddings=lambda: head,
            get_output_embeddings=lambda: head,
        )
        record = {
            "source_id": "x",
            "source_panel": "H150",
            "panel": "ORIG",
            "gold_empty": False,
            "input_ids": [0, 3, 2],
            "calls": [
                {
                    "id": "x:0",
                    "step": 0,
                    "terminal": False,
                    "start": 1,
                    "end": 3,
                    "name_positions": [1],
                }
            ],
        }
        got = score_batch(model, [record], eos_ids={1, 2}, call_token=3, pad_token=0)[0]
        self.assertFalse(got["calls"][0]["teacher_forced_exact"])
        self.assertEqual(got["calls"][0]["name_tokens_correct"], 1)
        self.assertFalse(got["first"]["first_is_eos"])
        self.assertTrue(got["first"]["eos_vs_call_is_eos"])
        good = copy.deepcopy(record)
        good["input_ids"][-1] = 3
        self.assertTrue(
            score_batch(model, [good], eos_ids={1, 2}, call_token=3, pad_token=0)[0][
                "calls"
            ][0]["teacher_forced_exact"]
        )
