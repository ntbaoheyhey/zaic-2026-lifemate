import copy
import importlib.util
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v20_ddp_cuda import replica_batches, replica_weight
from v20_g0_cuda import assistant_logits


class ReplicaTests(unittest.TestCase):
    def test_each_source_once_longest_first_and_no_tail_drop(self):
        rows = [
            {"id": str(i), "input_ids": [0] * n} for i, n in enumerate([3, 9, 7, 2, 4])
        ]
        for epoch in (0, 1):
            batches = replica_batches(rows, epoch)
            self.assertEqual(
                sorted(i for batch in batches for i in batch), list(range(5))
            )
            self.assertEqual(batches, replica_batches(rows, epoch))
            self.assertEqual(len(batches[-1]), 1)
        self.assertEqual(replica_batches(rows, 0)[0], [1, 2])
        with self.assertRaises(ValueError):
            replica_batches(rows + rows[:1], 0)

    @unittest.skipUnless(importlib.util.find_spec("torch"), "Optional torch runtime")
    def test_averaged_replica_gradients_match_serial_variable_length_mean(self):
        import torch

        class Tiny(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.embedding = torch.nn.Embedding(17, 7)
                self.head = torch.nn.Linear(7, 17)

            def get_input_embeddings(self):
                return self.embedding

            def forward(self, input_ids, logits_to_keep, use_cache):
                return SimpleNamespace(
                    logits=self.head(self.embedding(input_ids)[:, logits_to_keep])
                )

        rows = [
            {"input_ids": [1, 2, 3, 4], "labels": [-100, -100, 3, 4]},
            {"input_ids": [5, 6, 7], "labels": [-100, 6, 7]},
        ]
        for count in (1, 2):
            torch.manual_seed(2026)
            serial = Tiny()
            replicas = [copy.deepcopy(serial) for _ in range(2)]
            losses = []
            for row in rows[:count]:
                logits, targets = assistant_logits(serial, row)
                losses.append(torch.nn.functional.cross_entropy(logits, targets))
            (sum(losses) / count).backward()
            for rank, replica in enumerate(replicas):
                calls = []

                def forward(replica=replica, calls=calls, **kwargs):
                    calls.append(True)
                    return replica(**kwargs)

                logits, targets = assistant_logits(
                    replica, rows[rank if rank < count else 0], forward_model=forward
                )
                (
                    torch.nn.functional.cross_entropy(logits, targets)
                    * replica_weight(rank, count)
                ).backward()
                self.assertEqual(calls, [True])
            for expected, left, right in zip(
                serial.parameters(),
                replicas[0].parameters(),
                replicas[1].parameters(),
                strict=True,
            ):
                torch.testing.assert_close((left.grad + right.grad) / 2, expected.grad)


if __name__ == "__main__":
    unittest.main()
