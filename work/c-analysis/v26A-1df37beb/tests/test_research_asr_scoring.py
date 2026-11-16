import copy
import unittest

from score_research_asr_context import summarize


class ResearchASRScoringTests(unittest.TestCase):
    def setUp(self):
        self.requests = [
            {"audio": "one.wav", "source_id": "one", "entities": ["Bếp", "Khách"]}
        ]
        self.references = {"one.wav": "Bếp năm trăm nghìn"}
        self.predictions = [
            {
                "audio": "one.wav",
                "source_id": "one",
                "arms": {
                    "asr2": {
                        "text": "bép năm trăm nghìn",
                        "seconds": 1.0,
                        "context_tokens": 0,
                    },
                    "asr2-context": {
                        "text": "Bếp năm trăm nghìn",
                        "seconds": 1.1,
                        "context_tokens": 3,
                    },
                },
            }
        ]

    def test_names_are_reference_present_and_numbers_are_normalized(self):
        result = summarize(self.requests, self.references, self.predictions)
        self.assertTrue(result["passed"])
        self.assertEqual(result["arms"]["asr2"]["names"], 1)
        self.assertEqual(result["arms"]["asr2"]["number_recall"], 1)
        self.assertEqual(result["name_recall_delta_pp"], 100)

    def test_recall_gain_cannot_hide_worse_cer(self):
        pred = copy.deepcopy(self.predictions)
        pred[0]["arms"]["asr2-context"]["text"] += " sai" * 20
        self.assertFalse(summarize(self.requests, self.references, pred)["passed"])

    def test_cross_source_context_and_partial_pairs_rejected(self):
        pred = copy.deepcopy(self.predictions)
        pred[0]["source_id"] = "different"
        with self.assertRaises(ValueError):
            summarize(self.requests, self.references, pred)
        with self.assertRaises(ValueError):
            summarize(self.requests, self.references, [])

    def test_missing_name_denominator_does_not_pass(self):
        requests = copy.deepcopy(self.requests)
        requests[0]["entities"] = []
        self.assertFalse(
            summarize(requests, self.references, self.predictions)["passed"]
        )

    def test_context_budget_enforced_for_both_arms(self):
        for arm, tokens in [("asr2", 1), ("asr2-context", 201)]:
            pred = copy.deepcopy(self.predictions)
            pred[0]["arms"][arm]["context_tokens"] = tokens
            with self.assertRaises(ValueError):
                summarize(self.requests, self.references, pred)
