import shutil
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from c_audio_preproc import RATE, VARIANTS, energy_profile, preprocess
from c_profile_audio import trait_tags
from c_score_audio_preproc import c5_against_baselines, completed_variants, keep_checks


class AudioPreprocessingTests(unittest.TestCase):
    def tone(self, frequency=440, seconds=4):
        return (
            0.01 * np.sin(2 * np.pi * frequency * np.arange(seconds * RATE) / RATE)
        ).astype(np.float32)

    def test_default_identity_trim_and_silence(self):
        x = np.r_[np.zeros(RATE), self.tone(), np.zeros(RATE)]
        self.assertIs(preprocess(x)[0], x)
        p = energy_profile(x)
        self.assertAlmostEqual(p["leading_silence_seconds"], 1, delta=0.02)
        trimmed, _ = preprocess(x, variant="trim")
        self.assertAlmostEqual(len(trimmed) / RATE, 4.3, delta=0.03)
        self.assertEqual(len(preprocess(np.zeros(RATE), variant="trim")[0]), RATE)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required for DSP smoke")
    def test_loudness_target_peak_and_pitch_preserving_tempo(self):
        x = self.tone()
        norm, metadata = preprocess(x, variant="loudnorm")
        self.assertAlmostEqual(float(metadata["output_i"]), -20, delta=0.3)
        self.assertLessEqual(np.max(np.abs(norm)), 10 ** (-1 / 20) + 0.01)
        slow, _ = preprocess(x, variant="stretch09")
        self.assertAlmostEqual(len(slow) / len(x), 1 / 0.9, delta=0.02)
        frequencies = np.fft.rfftfreq(len(slow), 1 / RATE)
        peak = frequencies[np.argmax(np.abs(np.fft.rfft(slow)))]
        self.assertAlmostEqual(peak, 440, delta=2)

    def test_highpass_and_mild_denoise_finite(self):
        x = self.tone(20)
        filtered, _ = preprocess(x, variant="highpass80")
        self.assertLess(np.std(filtered), np.std(x) / 10)
        cleaned, _ = preprocess(self.tone(), variant="denoise")
        self.assertEqual(len(cleaned), len(self.tone()))
        self.assertTrue(np.isfinite(cleaned).all())

    def test_trait_tags_are_train_lexicon_limited(self):
        self.assertTrue(trait_tags("dùm tôi nhé", {"dùm"})["regional"])
        self.assertFalse(trait_tags("dùm tôi nhé", set())["regional"])
        self.assertTrue(trait_tags("à không, đổi lại", set())["disfluent"])
        self.assertTrue(trait_tags("đặt đặt giúp", set())["disfluent"])

    def test_preprocess_keep_gate_is_not_cer_only(self):
        base = {"cer": 0.07, "broken_arguments": 10, "empty": 0}
        candidate = {**base, "cer": 0.067}
        self.assertTrue(all(keep_checks(base, candidate, 0.5).values()))
        for changed in [{"cer": 0.068}, {"broken_arguments": 11}, {"empty": 1}]:
            self.assertFalse(all(keep_checks(base, candidate | changed, 0.5).values()))
        self.assertFalse(all(keep_checks(base, candidate, 1.01).values()))

    def test_worse_paired_control_cannot_hide_shipping_regression(self):
        def metric(cer, lost):
            return {
                "cer": cer,
                "empty": 0,
                "classes": {
                    "E1": {"broken_arguments": lost},
                    "E2": {},
                    "E3": {},
                },
            }

        reduction, shipping_reduction, checks = c5_against_baselines(
            metric(0.09, 15), metric(0.07, 10), metric(0.08, 12)
        )
        self.assertGreaterEqual(reduction, 0.1)
        self.assertLess(shipping_reduction, 0)
        self.assertTrue(checks["cer_not_worse"])
        self.assertFalse(checks["shipping_cer_not_worse"])
        self.assertFalse(all(checks.values()))

    def test_terminal_partial_run_keeps_only_complete_receipted_variants(self):
        runtime = {"variants": {"none": {"clips": 534}, "trim": {"clips": 534}}}
        with self.assertRaises(ValueError):
            completed_variants(runtime)
        self.assertEqual(
            completed_variants(runtime, allow_partial=True), ["none", "trim"]
        )
        for variants in [
            {"trim": {"clips": 534}},
            {"none": {"clips": 533}},
            {"none": {"clips": 534}, "unknown": {"clips": 534}},
        ]:
            with self.assertRaises(ValueError):
                completed_variants({"variants": variants}, allow_partial=True)

    def test_complete_run_keeps_all_preregistered_variants(self):
        runtime = {
            "status": "complete",
            "variants": {name: {"clips": 534} for name in VARIANTS},
        }
        self.assertEqual(completed_variants(runtime), list(VARIANTS))


if __name__ == "__main__":
    unittest.main()
