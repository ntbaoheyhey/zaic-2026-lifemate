"""Opt-in stochastic decoding for TRAIN rollouts; never used by deployment."""

import hashlib
import json
import math
from contextlib import contextmanager
from dataclasses import dataclass


@dataclass(frozen=True)
class SamplingConfig:
    temperature: float
    top_p: float
    top_k: int
    seed: int

    def __post_init__(self):
        if (
            not isinstance(self.temperature, (int, float))
            or not math.isfinite(self.temperature)
            or self.temperature <= 0
            or not isinstance(self.top_p, (int, float))
            or not 0 < self.top_p <= 1
            or type(self.top_k) is not int
            or self.top_k < 0
            or type(self.seed) is not int
            or not 0 <= self.seed < 2**63
        ):
            raise ValueError("Invalid explicit training sampling recipe")

    def generation_kwargs(self):
        return {
            "do_sample": True,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "top_k": self.top_k,
        }


def generation_seed(seed, source_id, attempt, step):
    """Stable independent stream per source, attempt and completion call."""
    if (
        type(seed) is not int
        or not 0 <= seed < 2**63
        or not isinstance(source_id, str)
        or not source_id
        or any(type(v) is not int or v < 0 for v in (attempt, step))
    ):
        raise ValueError("Invalid sampling stream identity")
    value = json.dumps([seed, source_id, attempt, step], separators=(",", ":"))
    return int.from_bytes(hashlib.sha256(value.encode()).digest()[:8], "big") % 2**63


class _SamplingModel:
    def __init__(self, model, recipe):
        self._model = model
        self._recipe = recipe

    def __getattr__(self, name):
        return getattr(self._model, name)

    def __call__(self, *args, **kwargs):
        return self._model(*args, **kwargs)

    def generate(self, *args, **kwargs):
        if kwargs.get("do_sample") is not False:
            raise ValueError("Expected unchanged deterministic backend generation")
        return self._model.generate(*args, **{**kwargs, **self._recipe})


class TrainingSampler:
    """Wrap a private backend inside one bounded TRAIN attempt at a time.

    This controls RNG and decoding only. Callers must create a fresh ToolEnv
    and use the existing hard process watchdog; this class is not a runner.
    """

    def __init__(self, backend, config, *, allowed_sources, heldout_sources):
        if not isinstance(config, SamplingConfig):
            raise TypeError("SamplingConfig is required")
        allowed, heldout = frozenset(allowed_sources), frozenset(heldout_sources)
        if (
            not allowed
            or allowed & heldout
            or any(not isinstance(s, str) or not s for s in allowed | heldout)
        ):
            raise ValueError("Require disjoint explicit TRAIN and heldout sources")
        self.backend = backend
        self.config = config
        self.allowed_sources = allowed
        self._active = None

    def __getattr__(self, name):
        return getattr(self.backend, name)

    def start_sample(self):
        self.backend.start_sample()

    @contextmanager
    def attempt(self, source_id, attempt):
        if source_id not in self.allowed_sources:
            raise ValueError("Source is not in the frozen TRAIN allowlist")
        generation_seed(self.config.seed, source_id, attempt, 0)
        if self._active is not None:
            raise ValueError("Training sampling attempts must not overlap")
        self.start_sample()
        self._active = {"source_id": source_id, "attempt": attempt, "seeds": []}
        receipt = self._active
        try:
            yield receipt
        finally:
            self._active = None
            self.start_sample()

    def complete(self, messages, max_tokens, deadline, tools=None):
        if self._active is None:
            raise ValueError("Sampling requires an explicit TRAIN attempt")
        import torch

        model = self.backend.model
        device = torch.device(model.device)
        if device.type not in {"cpu", "cuda"}:
            raise ValueError("Only CPU contracts or a single CUDA device are supported")
        devices = [] if device.type == "cpu" else [device.index or 0]
        if device.type == "cuda" and torch.cuda.device_count() != 1:
            raise ValueError("Sampling requires one visible GPU")
        seed = generation_seed(
            self.config.seed,
            self._active["source_id"],
            self._active["attempt"],
            len(self._active["seeds"]),
        )
        self._active["seeds"].append(seed)
        # Keep both CPU and the sole CUDA RNG unchanged outside this completion.
        with torch.random.fork_rng(devices=devices):
            torch.random.default_generator.manual_seed(seed)
            if devices:
                torch.cuda.default_generators[devices[0]].manual_seed(seed)
            self.backend.model = _SamplingModel(model, self.config.generation_kwargs())
            try:
                return self.backend.complete(
                    messages, max_tokens, deadline, tools=tools
                )
            finally:
                self.backend.model = model
