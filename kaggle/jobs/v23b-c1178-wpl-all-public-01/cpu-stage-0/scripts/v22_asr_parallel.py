"""Synchronous final ASR fitting, with one full replica per visible GPU."""

from contextlib import nullcontext
from datetime import timedelta


def partition(rows, rank, world_size):
    if world_size not in (1, 2) or not 0 <= rank < world_size:
        raise ValueError("Require one or two ranks")
    if not rows or len(rows) % world_size:
        raise ValueError("Every global batch must divide evenly across ranks")
    return rows[rank::world_size]


class FinalParallel:
    def __init__(self, rank=0, world_size=1, rendezvous=None, *, backend="nccl"):
        partition(list(range(world_size)), rank, world_size)
        self.rank, self.world_size = rank, world_size
        self.primary = rank == 0
        self.device = "cpu" if backend == "gloo" else "cuda:0"
        if world_size == 2:
            import torch
            import torch.distributed as dist

            if not rendezvous or backend not in {"nccl", "gloo"}:
                raise ValueError("Require a local rendezvous and known backend")
            if backend == "nccl":
                if torch.cuda.device_count() != 1:
                    raise ValueError("Expose one GPU per training process")
                torch.cuda.set_device(0)
            dist.init_process_group(
                backend=backend,
                init_method=rendezvous,
                rank=rank,
                world_size=world_size,
                timeout=timedelta(minutes=15),
            )

    def wrap(self, model):
        if self.world_size == 1:
            return model
        from torch.nn.parallel import DistributedDataParallel

        return DistributedDataParallel(
            model,
            device_ids=None if self.device == "cpu" else [0],
            broadcast_buffers=False,
            gradient_as_bucket_view=True,
        )

    def accumulation(self, model, last):
        return model.no_sync() if self.world_size > 1 and not last else nullcontext()

    def flag(self, value):
        if self.world_size == 1:
            return bool(value)
        import torch
        import torch.distributed as dist

        flag = torch.tensor(int(bool(value)), device=self.device)
        dist.broadcast(flag, src=0)
        return bool(flag.item())

    def barrier(self):
        if self.world_size > 1:
            import torch.distributed as dist

            dist.barrier()

    def close(self):
        if self.world_size > 1:
            import torch.distributed as dist

            dist.destroy_process_group()
