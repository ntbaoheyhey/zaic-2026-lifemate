"""Four reproducible train-only rollouts without changing production decoding."""

from __future__ import annotations

import hashlib

from v20_g1_evaluate import G1GoldSample


def sampling_options(index):
    if type(index) is not int or index not in range(4):
        raise ValueError("Require one greedy and three sampled rollouts")
    return (
        {"do_sample": False}
        if index == 0
        else {"do_sample": True, "temperature": 0.8, "top_p": 0.95, "top_k": 0}
    )


def rollout_seed(task, index):
    sampling_options(index)
    if task.startswith(("public_", "private_")):
        raise ValueError("Sampling is restricted to training sources")
    if index == 0:
        return 2026
    return int.from_bytes(
        hashlib.sha256(f"v25-D-R:2026:{task}:{index}".encode()).digest()[:4], "big"
    )


class SampledGoldSample(G1GoldSample):
    """Keep the parent's merge, cache, controller and fresh ToolEnv boundary."""

    def __init__(self, settings):
        super().__init__(settings)
        self.rollout_index = 0
        generate = self.backend.model.generate

        def sampled_generate(*args, **kwargs):
            return generate(*args, **{**kwargs, **sampling_options(self.rollout_index)})

        self.backend.model.generate = sampled_generate

    def __call__(self, row, publish):
        import random

        import numpy as np
        import torch

        row = dict(row)
        self.rollout_index = row.pop("rollout_index")
        seed = rollout_seed(row["id"], self.rollout_index)
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        result = super().__call__(row, publish)
        result["trace"]["sampling"] = {
            "index": self.rollout_index,
            "seed": seed,
            **sampling_options(self.rollout_index),
        }
        return result
