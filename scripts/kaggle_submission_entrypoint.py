"""Compile CUDA kernels on synthetic tokens before accepting any real sample."""

import time

import submission_entrypoint
from cuda_audio import CudaAudioSample


def warmup_backend(backend):
    # No dataset, catalog, environment, few-shot example or user audio is read.
    # Each generate call owns a fresh cache; nothing is reused by real requests.
    for count in (64, 1024):
        backend.complete(
            [{"role": "user", "content": "0 " * count}],
            max_tokens=2,
            deadline=time.monotonic() + 480,
        )


class WarmedCudaAudioSample(CudaAudioSample):
    def __init__(self, settings):
        super().__init__(settings)
        started = time.monotonic()
        warmup_backend(self.backend)
        self.warmup_seconds = time.monotonic() - started

    def __call__(self, row, publish):
        result = super().__call__(row, publish)
        result["trace"]["synthetic_warmup_seconds"] = self.warmup_seconds
        return result


if __name__ == "__main__":
    submission_entrypoint.CudaAudioSample = WarmedCudaAudioSample
    submission_entrypoint.main()
