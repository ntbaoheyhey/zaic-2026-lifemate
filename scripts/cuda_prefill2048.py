"""Measure larger sample-local prefill chunks with unchanged controller settings."""

import submission_entrypoint
from cuda_audio import CudaAudioSample
from cuda_warmup import synthetic_warmup

from lifemate.cuda_cache import CudaPrefixCache


class LargePrefillCudaAudioSample(CudaAudioSample):
    def __init__(self, settings):
        super().__init__(settings)
        self.backend.prefix_cache = CudaPrefixCache(chunk_size=2048)
        self.warmup_seconds = synthetic_warmup(self.backend, self.asr)
        self.reset_memory_peak()

    def __call__(self, row, publish):
        result = super().__call__(row, publish)
        result["trace"].update(
            synthetic_warmup_seconds=self.warmup_seconds,
            cuda_prefix_cache=True,
            cuda_prefill_chunk_size=2048,
        )
        return result


if __name__ == "__main__":
    submission_entrypoint.CudaAudioSample = LargePrefillCudaAudioSample
    submission_entrypoint.main()
