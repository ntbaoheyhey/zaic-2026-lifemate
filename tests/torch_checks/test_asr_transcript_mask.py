import sys
import unittest
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from train_asr_lora_cuda import transcript_labels


class ASRTranscriptMaskTests(unittest.TestCase):
    def test_right_padding_and_eos_equal_pad_preserve_actual_eos(self):
        ids = torch.tensor([[1, 2, 3, 0, 0], [1, 2, 4, 5, 0]])
        mask = torch.tensor([[1, 1, 1, 1, 0], [1, 1, 1, 1, 1]])
        prefix = torch.tensor([[1, 2], [1, 2]])
        actual = transcript_labels(ids, mask, prefix, torch.ones_like(prefix))
        self.assertEqual(
            actual.tolist(), [[-100, -100, 3, 0, -100], [-100, -100, 4, 5, 0]]
        )

    def test_left_padding_and_variable_prefixes(self):
        ids = torch.tensor([[0, 1, 2, 3], [1, 2, 4, 3]])
        mask = torch.tensor([[0, 1, 1, 1], [1, 1, 1, 1]])
        prefixes = torch.tensor([[0, 1], [1, 2]])
        prefix_mask = torch.tensor([[0, 1], [1, 1]])
        actual = transcript_labels(ids, mask, prefixes, prefix_mask)
        self.assertEqual(actual.tolist(), [[-100, -100, 2, 3], [-100, -100, 4, 3]])

    def test_mismatched_prefix_and_empty_completion_fail(self):
        ids = torch.tensor([[1, 2, 3]])
        for prefix in (torch.tensor([[2]]), ids, torch.tensor([[]], dtype=torch.long)):
            with self.assertRaises(ValueError):
                transcript_labels(
                    ids, torch.ones_like(ids), prefix, torch.ones_like(prefix)
                )

    def test_only_completion_positions_receive_loss_gradient(self):
        ids = torch.tensor([[1, 2, 3, 0, 0]])
        labels = transcript_labels(
            ids,
            torch.tensor([[1, 1, 1, 1, 0]]),
            torch.tensor([[1, 2]]),
            torch.ones(1, 2),
        )
        logits = torch.randn(1, 5, 6, requires_grad=True)
        loss = torch.nn.functional.cross_entropy(
            logits[:, :-1].reshape(-1, 6), labels[:, 1:].reshape(-1)
        )
        loss.backward()
        self.assertEqual(logits.grad[0, 0].abs().sum().item(), 0)
        self.assertGreater(logits.grad[0, 1:3].abs().sum().item(), 0)
        self.assertEqual(logits.grad[0, 3:].abs().sum().item(), 0)


if __name__ == "__main__":
    unittest.main()
