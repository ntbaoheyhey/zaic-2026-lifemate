"""Measure opt-in CUDA prefix reuse with the same synthetic warmup and watchdog."""

import submission_entrypoint
from cuda_audio import CudaAudioSample
from cuda_warmup import synthetic_warmup

from lifemate.cuda_cache import CudaPrefixCache


class CachedCudaAudioSample(CudaAudioSample):
    def __init__(self, settings):
        super().__init__(settings)
        self.backend.prefix_cache = CudaPrefixCache()
        self.warmup_seconds = synthetic_warmup(self.backend, self.asr)
        self.reset_memory_peak()

    def __call__(self, row, publish):
        result = super().__call__(row, publish)
        result["trace"].update(
            synthetic_warmup_seconds=self.warmup_seconds, cuda_prefix_cache=True
        )
        return result


if __name__ == "__main__":
    submission_entrypoint.CudaAudioSample = CachedCudaAudioSample
    submission_entrypoint.main()
