import unittest

from r11_argument_audit import align, audit_sample, sources


class ArgumentAuditTests(unittest.TestCase):
    def test_numeric_substring_does_not_count_as_input_evidence(self):
        self.assertEqual(sources("12", [("input", {"text": "số 123"})]), [])
        self.assertEqual(sources("12", [("input", {"text": "số 12, nhé"})]), ["input"])

    def test_future_observation_cannot_ground_current_argument(self):
        pred = {"name": "demo.set", "arguments": {"id": "bad"}}
        gold = {"name": "demo.set", "arguments": {"id": "future"}}
        row = {
            "id": "x",
            "audio_text": "đổi tên",
            "history": [],
            "context": {"installed_apps": {"demo": {"tools": ["demo.set"]}}},
        }
        label = {
            "predicted_calls": [pred],
            "gold_calls": [gold],
            "category": "wrong_argument",
        }
        trace = {"trace": [{"executed": pred, "result": {"id": "future"}}]}
        catalog = {
            "demo.set": {
                "parameters": {
                    "properties": {"id": {"type": "string", "x-ref": "demo.items.id"}}
                }
            }
        }
        report = audit_sample(row, label, trace, {}, catalog)
        self.assertEqual(report["mismatches"][0]["gold_sources_before_call"], [])
        self.assertTrue(report["any_unsupported_id"])

    def test_alignment_never_reuses_a_gold_call(self):
        predicted = [{"name": "demo", "arguments": {"x": n}} for n in [1, 1]]
        gold = [{"name": "demo", "arguments": {"x": n}} for n in [1, 2]]
        self.assertEqual(set(align(predicted, gold).values()), {0, 1})


if __name__ == "__main__":
    unittest.main()
