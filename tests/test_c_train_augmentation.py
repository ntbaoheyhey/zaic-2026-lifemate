import shutil
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from c_train_augmentation import augment_audio, rms, synthetic_noise


class TrainingAugmentationTests(unittest.TestCase):
    def test_disabled_is_identity_and_rng_unchanged(self):
        x = np.ones(16000, dtype=np.float32)
        rng = np.random.default_rng(42)
        state = str(rng.bit_generator.state)
        y, receipt = augment_audio(x, rng)
        self.assertIs(x, y)
        self.assertFalse(receipt["enabled"])
        self.assertEqual(str(rng.bit_generator.state), state)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
    def test_deterministic_finite_peak_safe_and_quiet(self):
        x = np.sin(np.arange(48000) * 2 * np.pi * 400 / 16000).astype(np.float32)
        quiet = False
        for seed in [0, 1, 2, 3, 4, 5, 6, 7]:
            a, ra = augment_audio(x, np.random.default_rng(seed), enabled=True)
            b, rb = augment_audio(x, np.random.default_rng(seed), enabled=True)
            np.testing.assert_array_equal(a, b)
            self.assertEqual(ra, rb)
            self.assertTrue(np.isfinite(a).all())
            if not ra["raw"]:
                self.assertLessEqual(float(abs(a).max()), 0.990001)
                self.assertGreaterEqual(ra["requested_gain_db"], -20)
                self.assertLessEqual(ra["requested_gain_db"], 6)
                quiet |= ra["effective_gain_db"] < -10 and rms(a) < rms(x) / 3
        self.assertTrue(quiet)

    def test_noise_is_zero_mean_unit_rms_without_recordings(self):
        for pink in [False, True]:
            n = synthetic_noise(32000, np.random.default_rng(5), pink=pink)
            self.assertAlmostEqual(float(n.mean()), 0, places=10)
            self.assertAlmostEqual(rms(n), 1, places=10)


if __name__ == "__main__":
    unittest.main()
