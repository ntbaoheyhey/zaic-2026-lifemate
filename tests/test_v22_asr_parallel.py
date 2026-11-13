import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from v22_asr_parallel import FinalParallel, partition


def gradient_worker(rank, directory):
    import torch

    torch.set_num_threads(1)
    root = Path(directory)
    parallel = FinalParallel(rank, 2, (root / "rendezvous").as_uri(), backend="gloo")
    try:
        model = torch.nn.Linear(2, 1, bias=False)
        with torch.no_grad():
            model.weight.fill_(0.125)
        wrapped = parallel.wrap(model)
        optimizer = torch.optim.SGD(model.parameters(), lr=0.01)
        # Full and partial global batches, with unequal final microbatch lengths.
        for size in (16, 12, 16, 12):
            rows = partition(list(range(size)), rank, 2)
            optimizer.zero_grad(set_to_none=True)
            for offset in range(0, len(rows), 4):
                micro = rows[offset : offset + 4]
                x = torch.tensor([[v / 16, (v + 1) / 16] for v in micro])
                with parallel.accumulation(wrapped, offset + 4 >= len(rows)):
                    loss = (wrapped(x) - 0.5).square().mean()
                    (loss * len(micro) * 2 / size).backward()
            optimizer.step()
        # Rank zero governs stops/smoke; rank one's local clock must not diverge.
        assert parallel.flag(rank == 0)
        assert not parallel.flag(rank == 1)
        parallel.barrier()
        (root / f"rank{rank}.json").write_text(json.dumps(model.weight.tolist()))
    finally:
        parallel.close()


class ParallelTests(unittest.TestCase):
    def test_all_5036_clips_are_used_once_without_padding(self):
        seen = []
        for start in range(0, 5036, 16):
            batch = list(range(start, min(start + 16, 5036)))
            ranks = [partition(batch, rank, 2) for rank in range(2)]
            self.assertEqual(len(ranks[0]), len(ranks[1]))
            self.assertFalse(set(ranks[0]) & set(ranks[1]))
            seen.extend(ranks[0] + ranks[1])
        self.assertEqual(sorted(seen), list(range(5036)))

    def test_single_process_needs_no_torch_or_process_group(self):
        context = FinalParallel()
        model = object()
        self.assertIs(context.wrap(model), model)
        self.assertTrue(context.flag(True))
        self.assertFalse(context.flag(False))
        with context.accumulation(model, False):
            context.barrier()
        context.close()

    def test_uneven_or_invalid_ranks_fail_instead_of_duplicating_samples(self):
        for rows, rank, world in (([1], 0, 2), ([1, 2], 2, 2), ([1, 2], 0, 3)):
            with self.subTest(rank=rank, world=world), self.assertRaises(ValueError):
                partition(rows, rank, world)

    @unittest.skipUnless(importlib.util.find_spec("torch"), "torch runtime required")
    def test_two_replica_updates_equal_the_single_global_batch(self):
        import torch
        import torch.multiprocessing as mp

        torch.set_num_threads(1)
        reference = torch.nn.Linear(2, 1, bias=False)
        with torch.no_grad():
            reference.weight.fill_(0.125)
        optimizer = torch.optim.SGD(reference.parameters(), lr=0.01)
        for size in (16, 12, 16, 12):
            x = torch.tensor([[v / 16, (v + 1) / 16] for v in range(size)])
            optimizer.zero_grad(set_to_none=True)
            (reference(x) - 0.5).square().mean().backward()
            optimizer.step()
        with tempfile.TemporaryDirectory() as temporary:
            mp.spawn(gradient_worker, args=(temporary,), nprocs=2, join=True)
            for rank in range(2):
                actual = torch.tensor(
                    json.loads((Path(temporary) / f"rank{rank}.json").read_text())
                )
                torch.testing.assert_close(actual, reference.weight.detach())


if __name__ == "__main__":
    unittest.main()
