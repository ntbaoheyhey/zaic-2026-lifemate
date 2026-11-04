"""Change only Qwen convolution; retain BEST budgets, exact cache and warmup."""

import submission_entrypoint
from cuda_exact_cache import ExactPrefixCudaAudioSample
from fla_conv_runtime import install_fla_convolution


class FlaConvCudaAudioSample(ExactPrefixCudaAudioSample):
    def __init__(self, settings):
        self.conv_runtime = install_fla_convolution()
        super().__init__(settings)

    def __call__(self, row, publish):
        result = super().__call__(row, publish)
        result["trace"]["cuda_convolution"] = self.conv_runtime
        return result


if __name__ == "__main__":
    submission_entrypoint.CudaAudioSample = FlaConvCudaAudioSample
    submission_entrypoint.main()
