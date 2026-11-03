"""Regression for Transformers 5.13 BatchEncoding default, without any model."""

import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import torch
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from transformers import PreTrainedTokenizerFast

from lifemate.backends import TransformersBackend


class TransformersRequestTests(unittest.TestCase):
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
