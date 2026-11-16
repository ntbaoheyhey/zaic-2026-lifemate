import time
import unittest
from unittest.mock import Mock, patch

from cuda_prefill2048 import LargePrefillCudaAudioSample
from test_cuda_prefix_cache import Tokens, forward

from lifemate.cuda_cache import CudaPrefixCache


class CudaLargePrefillTests(unittest.TestCase):
    def test_coarse_chunks_preserve_prefix_boundary_and_generation_isolation(self):
        cache, model = CudaPrefixCache(2048), Mock(side_effect=forward)
        working, reused = cache.prepare(
            model, Tokens(range(8193)), range(8192), time.monotonic() + 5
        )
        self.assertEqual(model.call_count, 4)
        self.assertEqual(reused, 0)
        self.assertEqual(working.get_seq_length(), 8192)
        working.values.append(99999)
        working, reused = cache.prepare(
            model, Tokens(range(9000)), range(8999), time.monotonic() + 5
        )
        self.assertEqual(reused, 8192)
        self.assertEqual(model.call_count, 4)
        self.assertEqual(working.values, list(range(8192)))
        cache.clear()
        self.assertIsNone(cache.cache)

    def test_runner_warms_selected_chunk_before_real_sample_and_records_it(self):
        def initialize(sample, settings):
            sample.backend, sample.asr = Mock(), Mock()
            sample.reset_memory_peak = Mock()

        def warm(backend, asr):
            self.assertEqual(backend.prefix_cache.chunk_size, 2048)
            return 1.5

        with (
            patch("cuda_prefill2048.CudaAudioSample.__init__", initialize),
            patch("cuda_prefill2048.synthetic_warmup", side_effect=warm),
            patch(
                "cuda_prefill2048.CudaAudioSample.__call__",
                return_value={"trace": {}, "prediction": {"tool_calls": []}},
            ),
        ):
            sample = LargePrefillCudaAudioSample({})
            sample.reset_memory_peak.assert_called_once()
            result = sample({"id": "synthetic"}, Mock())
        self.assertEqual(result["trace"]["cuda_prefill_chunk_size"], 2048)
        self.assertEqual(result["trace"]["synthetic_warmup_seconds"], 1.5)


if __name__ == "__main__":
    unittest.main()
