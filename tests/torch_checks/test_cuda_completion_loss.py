import copy
import importlib.util
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import torch

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location(
    "train_lora_cuda", SCRIPTS / "train_lora_cuda.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ToyModel(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = torch.nn.Embedding(7, 4)
        self.head = torch.nn.Linear(4, 7)

    def forward(self, input_ids, use_cache=False, logits_to_keep=0):
        hidden = self.embedding(input_ids)
        if logits_to_keep:
            hidden = hidden[:, -logits_to_keep:]
        return SimpleNamespace(logits=self.head(hidden))


class CompletionLossTorchTests(unittest.TestCase):
    def test_selected_logits_match_full_mask_loss_and_gradients(self):
        torch.manual_seed(2026)
        reference = ToyModel()
        selected = copy.deepcopy(reference)
        tokens = torch.tensor([1, 2, 3, 4, 5])
        logits = reference(tokens[:-1].unsqueeze(0)).logits
        expected = torch.nn.functional.cross_entropy(
            logits[:, 2:, :].reshape(-1, 7), tokens[3:]
        )
        expected.backward()
        actual, count = module.completion_loss(selected, tokens, 3)
        actual.backward()
        self.assertEqual(count, 2)
        self.assertTrue(torch.allclose(expected, actual, atol=1e-7))
        for a, b in zip(reference.parameters(), selected.parameters(), strict=True):
            self.assertTrue(torch.allclose(a.grad, b.grad, atol=1e-7))

    def test_invalid_span_and_unsupported_model_fail_closed(self):
        tokens = torch.tensor([1, 2, 3])
        for offset in (0, 3):
            with self.assertRaises(ValueError):
                module.completion_loss(ToyModel(), tokens, offset)

        class IgnoresSelection(ToyModel):
            def forward(self, input_ids, **kwargs):
                return super().forward(input_ids)

        with self.assertRaises(ValueError):
            module.completion_loss(IgnoresSelection(), tokens, 2)

    def test_evaluation_is_completion_token_weighted_and_restores_mode(self):
        model = ToyModel()
        with patch.object(
            module,
            "completion_loss",
            side_effect=[(torch.tensor(2.0), 1), (torch.tensor(4.0), 3)],
        ):
            loss = module.evaluate(
                model,
                [([1, 2], 1), ([1, 2, 3, 4], 1)],
                torch.device("cpu"),
                torch.bfloat16,
            )
        self.assertEqual(loss, 3.5)
        self.assertTrue(model.training)
