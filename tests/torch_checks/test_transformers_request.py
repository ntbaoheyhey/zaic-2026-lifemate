"""Regression for Transformers 5.13 BatchEncoding default, without any model."""

import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import torch
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from transformers import PreTrainedTokenizerFast

from lifemate.backends import TransformersBackend


class TransformersRequestTests(unittest.TestCase):
    def test_completed_eos_survives_soft_boundary_but_partial_output_is_rejected(self):
        tokenizer = PreTrainedTokenizerFast(
            tokenizer_object=Tokenizer(
                WordLevel({"synthetic": 0, "<end>": 1, "<unk>": 2}, unk_token="<unk>")
            ),
            unk_token="<unk>",
            eos_token="<end>",
            chat_template="{{ messages[0]['content'] }}",
        )
        for complete in (True, False):
            with self.subTest(complete=complete):
                backend = TransformersBackend.__new__(TransformersBackend)
                backend.tokenizer = tokenizer
                backend.context_limit = 100
                backend.model = SimpleNamespace(
                    device=torch.device("cpu"),
                    generation_config=SimpleNamespace(eos_token_id=1),
                    generate=Mock(
                        return_value=torch.tensor([[0, 0, 1 if complete else 0]])
                    ),
                )
                with patch("lifemate.backends.time.monotonic", return_value=27.6):
                    if complete:
                        self.assertEqual(
                            backend.complete(
                                [{"role": "user", "content": "synthetic"}], 4, 27.5
                            ),
                            "synthetic",
                        )
                    else:
                        with self.assertRaises(TimeoutError):
                            backend.complete(
                                [{"role": "user", "content": "synthetic"}], 4, 27.5
                            )

    def test_chat_template_returns_tensor_for_cuda_backend(self):
        tokenizer = PreTrainedTokenizerFast(
            tokenizer_object=Tokenizer(
                WordLevel({"synthetic": 0, "<unk>": 1}, unk_token="<unk>")
            ),
            unk_token="<unk>",
            chat_template="{{ messages[0]['content'] }}",
        )
        backend = TransformersBackend.__new__(TransformersBackend)
        backend.tokenizer = tokenizer
        backend.context_limit = 100
        backend.model = SimpleNamespace(
            device=torch.device("cpu"),
            generation_config=SimpleNamespace(eos_token_id=1),
            generate=Mock(return_value=torch.tensor([[0, 1]])),
        )
        backend.complete(
            [{"role": "user", "content": "synthetic"}], 2, time.monotonic() + 5
        )
        tokens = backend.model.generate.call_args.args[0]
        self.assertIsInstance(tokens, torch.Tensor)
        self.assertEqual(tokens.shape, (1, 1))
        self.assertEqual(backend.last_prompt_tokens, 1)

    def test_chat_eos_stops_generation_before_a_fabricated_followup(self):
        tokenizer = PreTrainedTokenizerFast(
            tokenizer_object=Tokenizer(
                WordLevel(
                    {"synthetic": 0, "<text_end>": 1, "<turn_end>": 2, "<unk>": 3},
                    unk_token="<unk>",
                )
            ),
            unk_token="<unk>",
            eos_token="<turn_end>",
            chat_template="{{ messages[0]['content'] }}",
        )
        backend = TransformersBackend.__new__(TransformersBackend)
        backend.tokenizer = tokenizer
        backend.context_limit = 100

        def generate(tokens, *, eos_token_id, **kwargs):
            output = tokens[0].tolist()
            for token in (0, 2, 0, 1):
                output.append(token)
                if token in eos_token_id:
                    break
            return torch.tensor([output])

        backend.model = SimpleNamespace(
            device=torch.device("cpu"),
            generation_config=SimpleNamespace(eos_token_id=1),
            generate=Mock(side_effect=generate),
        )
        result = backend.complete(
            [{"role": "user", "content": "synthetic"}],
            4,
            time.monotonic() + 5,
            tools=[],
        )
        self.assertEqual(result, "synthetic")
        self.assertEqual(backend.last_generated_tokens, 2)
        self.assertEqual(backend.last_finish_reason, "stop")
        self.assertEqual(
            backend.model.generate.call_args.kwargs["eos_token_id"], [1, 2]
        )
        self.assertEqual(backend.model.generation_config.eos_token_id, 1)
