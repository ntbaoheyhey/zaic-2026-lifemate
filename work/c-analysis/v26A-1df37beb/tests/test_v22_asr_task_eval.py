import copy
import unittest

from v22_asr_task_eval import verdict


def fixture(gain=0.03, seconds=4.5, asr_params=782_426_112):
    def panel(value):
        return {
            "complete": True,
            "execution_errors": 0,
            "details": [
                {
                    "id": f"s{i}",
                    "score_with_recorded_timeouts": value,
                    "elapsed_seconds": 25,
                    "timed_out": False,
                }
                for i in range(152)
            ],
        }

    metadata = {
        "spec_sha256": "fixed-llm-and-controller",
        "bundle_sha256": "fixed-a152",
        "watchdog_seconds": 50,
        "batch_all_sample_clips": True,
        "parameters_conservative": {"llm": 4_411_424_256, "asr": asr_params},
        "asr_name": "candidate",
    }
    control = {**metadata, "asr_name": "ASR2"}
    traces = [{"id": f"s{i}", "asr_seconds": seconds} for i in range(152)]
    return panel(0.4 + gain), panel(0.4), metadata, control, traces


class PairedASRTests(unittest.TestCase):
    def test_gain_parameter_and_speed_requirements_are_joint(self):
        self.assertTrue(verdict(*fixture())["promote"])
        for args in ({"gain": 0.01}, {"seconds": 5.01}, {"asr_params": 1_588_575_744}):
            with self.subTest(args=args):
                self.assertFalse(verdict(*fixture(**args))["promote"])
        self.assertTrue(verdict(*fixture(seconds=5))["promote"])

    def test_thirty_second_report_zeros_slow_samples(self):
        args = fixture()
        args[0]["details"][0]["elapsed_seconds"] = 31
        result = verdict(*args)
        self.assertAlmostEqual(result["a152_at_50"]["value"], 43)
        self.assertAlmostEqual(result["a152_at_30"]["value"], 43 * 151 / 152)
        self.assertEqual(result["a152_at_30"]["timeouts"], 1)

    def test_unpaired_checkpoints_panels_and_decoding_are_rejected(self):
        for key in (
            "spec_sha256",
            "bundle_sha256",
            "watchdog_seconds",
            "batch_all_sample_clips",
        ):
            args = fixture()
            args[3][key] = "changed"
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "settings differ"),
            ):
                verdict(*args)

    def test_missing_or_reordered_samples_are_rejected(self):
        for mutation in ("incomplete", "missing", "reordered"):
            args = copy.deepcopy(fixture())
            if mutation == "incomplete":
                args[0]["complete"] = False
            elif mutation == "missing":
                args[0]["details"].pop()
            else:
                args[4].reverse()
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                verdict(*args)

    def test_unobserved_latency_cannot_pass_the_speed_requirement(self):
        for invalid in (None, float("nan"), float("inf"), -1):
            args = fixture()
            args[4][0]["asr_seconds"] = invalid
            with (
                self.subTest(invalid=invalid),
                self.assertRaisesRegex(ValueError, "duration"),
            ):
                verdict(*args)


if __name__ == "__main__":
    unittest.main()
