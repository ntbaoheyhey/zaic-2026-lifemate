"""Untouched base-model inference with the reference sample-local prefix cache."""

from submission_runtime import CudaSubmissionSample


class BaseGoldSample(CudaSubmissionSample):
    def __init__(self, settings):
        from v21_offline_guard import install

        from lifemate.cuda_cache import CudaPrefixCache

        install()
        super().__init__(settings)
        self.backend.prefix_cache = CudaPrefixCache(exact_boundary=True)
