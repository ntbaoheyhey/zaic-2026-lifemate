import copy
import unittest

from v22_asr_export import validate_final


class ExportTests(unittest.TestCase):
    def records(self):
        selection = {
            "candidate": "W-PM",
            "revision": "pretrained-revision",
            "epochs": 2,
            "promoted": True,
            "decision_sha256": "paired-decision",
            "screen_cer": 0.08,
            "eligibility": {
                "revision": "pretrained-revision",
                "licence": "BSD-3-Clause",
                "release_date": "2024-02-18",
            },
        }
        identity = {k: selection[k] for k in ("candidate", "revision", "epochs")}
        identity.update(mode="final", fold=None, train_clips=5036, dev_clips=534)
        best = {**identity, "epoch": 2, "cer": 0.04}
        complete = {"epochs": 2, "smoke_passed": True}
        return identity, complete, best, selection

    def test_completed_promoted_fit_retains_original_release_eligibility(self):
        record = validate_final(*self.records())
        self.assertEqual(record["kind"], "whisper")
        self.assertEqual(record["name"], "W-PM")
        self.assertEqual(record["release_date"], "2024-02-18")

    def test_partial_unpromoted_and_crossfit_checkpoints_cannot_ship(self):
        cases = [
            (0, "mode", "crossfit"),
            (0, "train_clips", 4502),
            (0, "fold", 0),
            (1, "epochs", 1),
            (1, "smoke_passed", False),
            (2, "epoch", 1),
            (2, "revision", "another-checkpoint"),
            (2, "cer", 0.08),
            (2, "cer", float("nan")),
            (3, "promoted", False),
            (3, "decision_sha256", ""),
        ]
        for index, key, value in cases:
            records = copy.deepcopy(self.records())
            records[index][key] = value
            with self.subTest(index=index, key=key), self.assertRaises(ValueError):
                validate_final(*records)

    def test_ineligible_release_is_rejected_before_loading_weights(self):
        records = self.records()
        records[3]["eligibility"]["release_date"] = "2026-10-26"
        with self.assertRaisesRegex(ValueError, "eligible"):
            validate_final(*records)


if __name__ == "__main__":
    unittest.main()
