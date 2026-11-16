"""Opt-in, sample-local prefix snapshots for hybrid Transformers caches."""

import copy
import time


class CudaPrefixCache:
    def __init__(self, chunk_size=512, *, exact_boundary=False):
        self.chunk_size = chunk_size
        self.exact_boundary = exact_boundary
        self.clear()

    def clear(self):
        self.tokens = []
        self.cache = None

    def prepare(self, model, tokens, stable, deadline):
        """Retain the pre-generation boundary; never crop recurrent states."""
        prompt = tokens[0].tolist()
        stable = list(stable)
        boundary = (
            min(len(stable), len(prompt) - 1) if prompt[: len(stable)] == stable else 0
        )
        if not self.exact_boundary:
            boundary = boundary // self.chunk_size * self.chunk_size
        prefix = len(self.tokens)
        if not prefix or prompt[:prefix] != self.tokens or prefix > boundary:
            self.clear()
            prefix = 0
        if not boundary:
            return None, 0
        working = self.cache
        try:
            for start in range(prefix, boundary, self.chunk_size):
                if time.monotonic() >= deadline:
                    raise TimeoutError("Local CUDA prefill deadline exceeded")
                end = min(start + self.chunk_size, boundary)
                result = model(
                    input_ids=tokens[:, start:end],
                    past_key_values=working,
                    use_cache=True,
                    logits_to_keep=1,
                )
                working = result.past_key_values
                if working is None or working.get_seq_length() != end:
                    raise ValueError(
                        "CUDA prefix cache length differs from processed tokens"
                    )
            # generate() mutates its cache. Keep an independent snapshot before
            # the generation header, which can differ when rendered as history.
            self.cache = copy.deepcopy(working)
            self.tokens = prompt[:boundary]
            return working, prefix
        except BaseException:
            self.clear()
            raise
