"""Regression for merge-time OOM: allocate ASR only after the LLM is ready."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v20_g1_evaluate import G1AudioSample


class AudioStartupTests(unittest.TestCase):
    def construct(self, *, llm_count=4_400_000_000, merge_error=False):
        events = []

        def base(sample, settings):
            events.append("base")
            sample.tensor_count = 4_000_000_000
            sample.backend = SimpleNamespace(start_sample=lambda: None)

        def merge(sample, settings):
            events.append("merge")
            self.assertFalse(hasattr(sample, "asr"))
            if merge_error:
                raise RuntimeError("merge failed")
            sample.tensor_count = llm_count

        def asr(*args, **kwargs):
            events.append("asr")
            self.assertEqual(events, ["base", "merge", "asr"])
            param = SimpleNamespace(
                device=SimpleNamespace(type="cuda"), numel=lambda: 600_000_000
            )
            return SimpleNamespace(model=SimpleNamespace(parameters=lambda: [param]))

        with (
            patch("submission_runtime.CudaSubmissionSample.__init__", base),
            patch("v20_g1_evaluate.attach_adapter", merge),
            patch("lifemate.asr.TransformersASR", asr),
        ):
            return G1AudioSample({"asr_model": "fixture"}), events

    def test_asr_allocation_follows_merge(self):
        sample, events = self.construct()
        self.assertEqual(events, ["base", "merge", "asr"])
        self.assertEqual(sample.tensor_count + sample.asr_count, 5_000_000_000)
        self.assertTrue(callable(sample.reset_memory_peak))

    def test_merge_failure_prevents_asr_allocation(self):
        with self.assertRaisesRegex(RuntimeError, "merge failed"):
            self.construct(merge_error=True)

    def test_combined_limit_uses_post_merge_count(self):
        with self.assertRaisesRegex(ValueError, "below 6B"):
            self.construct(llm_count=5_400_000_000)
