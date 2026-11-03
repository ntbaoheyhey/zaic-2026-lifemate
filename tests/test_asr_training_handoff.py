import copy
import unittest

from register_asr_training_model import quality_gate


class ASRTrainingHandoffTests(unittest.TestCase):
    def evidence(self):
        summary = {
            "samples": 152,
            "selection_sha256": "selection",
            "platform": "mac-cpu",
            "asr": {
                "surface": {"unique_audio": {"cer": 0.13}},
                "slots": {"name-or-other-text": {"gold_present": 26, "asr_lost": 11}},
            },
        }
        meta = {
            "status": "completed",
            "completed_samples": 152,
            "identity": {
                "ids": list(range(152)),
                "selection_sha256": "selection",
                "dataset_sha256": "data",
                "manifest_sha256": "manifest",
                "catalog_sha256": "catalog",
                "audio_sha256": {"synthetic.wav": "hash"},
                "device": "cpu",
                "threads": 2,
            },
        }
        control = copy.deepcopy(summary)
        control["asr"]["surface"]["unique_audio"]["cer"] = 0.14075
        return summary, meta, control, copy.deepcopy(meta)

    def test_passing_quality_does_not_claim_latency_or_agent_gain(self):
        result = quality_gate(*self.evidence())
        self.assertEqual(result["names_retained"], 15)
        self.assertFalse(result["latency_measured"])
        self.assertFalse(result["agent_quality_measured"])
        self.assertNotIn("timing", result)

    def test_cer_and_name_retention_are_independent_requirements(self):
        for cer, lost in ((0.14075, 11), (float("nan"), 11), (0.13, 12)):
            evidence = self.evidence()
            evidence[0]["asr"]["surface"]["unique_audio"]["cer"] = cer
            evidence[0]["asr"]["slots"]["name-or-other-text"]["asr_lost"] = lost
            with self.subTest(cer=cer, lost=lost), self.assertRaises(ValueError):
                quality_gate(*evidence)

    def test_smoke_changed_ids_audio_and_non_cpu_evidence_are_rejected(self):
        for key, value in (
            ("ids", list(range(1, 153))),
            ("ids", [0] * 152),
            ("device", "mps"),
            ("threads", 5),
            ("audio_sha256", {"synthetic.wav": "different"}),
        ):
            evidence = self.evidence()
            evidence[1]["identity"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                quality_gate(*evidence)
        evidence = self.evidence()
        evidence[0]["samples"] = 2
        with self.assertRaises(ValueError):
            quality_gate(*evidence)
