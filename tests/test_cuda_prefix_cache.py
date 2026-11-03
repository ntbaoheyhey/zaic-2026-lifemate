import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from lifemate.cuda_cache import CudaPrefixCache


class Tokens:
    def __init__(self, values):
        self.values = list(values)

    def __getitem__(self, key):
        return Tokens(self.values[key[1]]) if isinstance(key, tuple) else self

    def tolist(self):
        return self.values


class Cache:
    def __init__(self, values=()):
        self.values = list(values)

    def get_seq_length(self):
        return len(self.values)


def forward(input_ids, past_key_values, **kwargs):
    cache = past_key_values if past_key_values is not None else Cache()
    cache.values.extend(input_ids.tolist())
    return SimpleNamespace(past_key_values=cache)


class CudaPrefixCacheTests(unittest.TestCase):
    def test_exact_boundary_keeps_tail_and_reuses_it_without_crossing_header(self):
        cache, model = (
            CudaPrefixCache(4, exact_boundary=True),
            Mock(side_effect=forward),
        )
        working, reused = cache.prepare(
            model, Tokens(range(11)), range(9), time.monotonic() + 5
        )
        self.assertEqual((reused, working.values), (0, list(range(9))))
        self.assertEqual(
            [c.kwargs["input_ids"].tolist() for c in model.call_args_list],
            [list(range(4)), list(range(4, 8)), [8]],
        )
        working.values.extend([999])
        working, reused = cache.prepare(
            model, Tokens(range(15)), range(13), time.monotonic() + 5
        )
        self.assertEqual(reused, 9)
        self.assertEqual(working.values, list(range(13)))
        self.assertEqual(model.call_count, 4)
        self.assertEqual(cache.cache.values, list(range(13)))

    def test_exact_boundary_leaves_one_generation_token_and_resets_on_changed_prefix(
        self,
    ):
        cache, model = (
            CudaPrefixCache(4, exact_boundary=True),
            Mock(side_effect=forward),
        )
        working, _ = cache.prepare(
            model, Tokens(range(8)), range(8), time.monotonic() + 5
        )
        self.assertEqual(working.get_seq_length(), 7)
        changed = [99] + list(range(1, 10))
        working, reused = cache.prepare(
            model, Tokens(changed), changed[:8], time.monotonic() + 5
        )
        self.assertEqual(reused, 0)
        self.assertEqual(working.values, changed[:8])

    def test_generation_mutation_is_excluded_and_later_turn_reuses_prefix(self):
        cache, model = CudaPrefixCache(4), Mock(side_effect=forward)
        working, reused = cache.prepare(
            model, Tokens(range(10)), range(8), time.monotonic() + 5
        )
        self.assertEqual(reused, 0)
        working.values.extend([999, 999])
        self.assertEqual(cache.cache.values, list(range(8)))
        working, reused = cache.prepare(
            model, Tokens(range(14)), range(12), time.monotonic() + 5
        )
        self.assertEqual(reused, 8)
        self.assertEqual(working.values, list(range(12)))
        self.assertEqual(model.call_count, 3)

    def test_changed_prompt_and_new_sample_cannot_reuse_previous_state(self):
        cache, model = CudaPrefixCache(4), Mock(side_effect=forward)
        cache.prepare(model, Tokens(range(10)), range(8), time.monotonic() + 5)
        changed = [99] + list(range(1, 10))
        working, reused = cache.prepare(
            model, Tokens(changed), changed[:8], time.monotonic() + 5
        )
        self.assertEqual(reused, 0)
        self.assertEqual(working.values, changed[:8])
        cache.clear()
        self.assertIsNone(cache.cache)
        self.assertEqual(cache.tokens, [])

    def test_template_mismatch_disables_cache_and_always_leaves_generation_input(self):
        cache = CudaPrefixCache(4)
        model = Mock(side_effect=forward)
        working, _ = cache.prepare(
            model, Tokens(range(8)), range(8), time.monotonic() + 5
        )
        self.assertEqual(working.get_seq_length(), 4)
        self.assertEqual(
            cache.prepare(model, Tokens(range(8)), [99], time.monotonic() + 5),
            (None, 0),
        )
        self.assertIsNone(cache.cache)

    def test_failed_or_expired_prefill_discards_partial_state(self):
        cache = CudaPrefixCache(4)
        for model, deadline, error in (
            (Mock(side_effect=forward), time.monotonic() - 1, TimeoutError),
            (
                Mock(side_effect=RuntimeError("failed")),
                time.monotonic() + 5,
                RuntimeError,
            ),
            (
                Mock(return_value=SimpleNamespace(past_key_values=Cache())),
                time.monotonic() + 5,
                ValueError,
            ),
        ):
            with self.assertRaises(error):
                cache.prepare(model, Tokens(range(10)), range(8), deadline)
            self.assertIsNone(cache.cache)
            self.assertEqual(cache.tokens, [])

    def test_backend_sample_boundary_clears_cache(self):
        from lifemate.backends import TransformersBackend

        backend = TransformersBackend.__new__(TransformersBackend)
        backend.prefix_cache = Mock()
        backend.start_sample()
        backend.prefix_cache.clear.assert_called_once_with()

    def test_cache_runner_is_explicit_and_requires_warmed_control(self):
        from prepare_kaggle_v5_audio import measurement_entrypoint

        self.assertEqual(
            measurement_entrypoint(False, False), "submission_entrypoint.py"
        )
        self.assertEqual(measurement_entrypoint(True, False), "cuda_warmup.py")
        self.assertEqual(measurement_entrypoint(True, True), "cuda_cached.py")
        with self.assertRaises(ValueError):
            measurement_entrypoint(False, True)
