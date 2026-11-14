"""Prevent a quality-only beam result from silently passing the timing gate."""

import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from v24_asr_beam import paired_decode, pilot_verdict


class BeamPilotTests(unittest.TestCase):
    def test_both_quality_alternatives_still_require_measured_latency(self):
        base = {"clips": 534, "cer": 0.06, "broken_arguments": 10, "empty": 0}
        for candidate in [dict(base, cer=0.057), dict(base, broken_arguments=9)]:
            self.assertEqual(pilot_verdict(base, candidate)["value"], "pending_latency")
            self.assertEqual(pilot_verdict(base, candidate, measured_over_30=14)["value"], "pass")
            self.assertEqual(pilot_verdict(base, candidate, measured_over_30=15)["value"], "fail")

    def test_empty_regression_and_incomplete_panel_cannot_pass(self):
        base = {"clips": 534, "cer": 0.06, "broken_arguments": 10, "empty": 0}
        self.assertEqual(pilot_verdict(base, dict(base, cer=0.05, empty=1),
                                      measured_over_30=0)["value"], "fail")
        with self.assertRaises(ValueError):
            pilot_verdict(base, dict(base, clips=533))

    def test_same_batches_and_only_beam_setting_changes(self):
        calls = []

        def generate(paths, **kwargs):
            calls.append((tuple(paths), kwargs))
            return ["transcript"] * len(paths)

        model = SimpleNamespace(generate=generate)

        def decode(paths, deadline, context):
            self.assertEqual(context, "")
            return model.generate(paths, num_beams=1, do_sample=False,
                                  max_new_tokens=256, language="vi")

        rows = [{"source_id": str(i % 152), "clip": str(i), "turn": "current",
                 "audio": str(i) + ".wav"} for i in range(534)]
        with tempfile.TemporaryDirectory() as folder:
            result = paired_decode(SimpleNamespace(model=model, decode=decode), rows,
                                   Path(folder), Path(folder) / "out", time.monotonic() + 30,
                                   lambda: None, lambda: None)
        self.assertEqual(result["greedy"]["clips"], 534)
        self.assertEqual(result["beam5"]["clips"], 534)
        for (pa, ka), (pb, kb) in zip(calls[:152], calls[152:], strict=True):
            self.assertEqual(pa, pb)
            self.assertEqual(ka, dict(kb, num_beams=1))
            self.assertEqual(kb["num_beams"], 5)
        self.assertIs(model.generate, generate)


if __name__ == "__main__":
    unittest.main()
