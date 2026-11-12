import copy
import unittest

from v22_release_qualify import compare


class QualificationTests(unittest.TestCase):
    def fixtures(self):
        ids = [f"public_{index:04d}" for index in range(20)]
        predictions = [
            {
                "id": sid,
                "tool_calls": [{"tool": "one"}, {"tool": "two"}],
                "state_hash": "final",
            }
            for sid in ids
        ]
        traces = [
            {
                "id": sid,
                "execution_error": False,
                "state_hash_known": True,
                "timed_out": False,
            }
            for sid in ids
        ]
        return (
            ids,
            {arm: copy.deepcopy(predictions) for arm in ("reference", "release")},
            {arm: copy.deepcopy(traces) for arm in ("reference", "release")},
        )

    def test_exact_pair_passes(self):
        ids, predictions, traces = self.fixtures()
        self.assertEqual(compare(ids, predictions, traces)["exact"], 20)
        self.assertEqual(compare(ids, predictions, traces)["status"], "PASS")

    def test_timeout_prefix_requires_actual_known_state_and_timeout_evidence(self):
        ids, predictions, traces = self.fixtures()
        predictions["release"][0].update(
            tool_calls=[{"tool": "one"}], state_hash="prefix"
        )
        self.assertEqual(compare(ids, predictions, traces)["status"], "FAIL")
        traces["release"][0]["soft_deadline_reached"] = True
        result = compare(ids, predictions, traces)
        self.assertEqual(
            (result["status"], result["exact"], result["timeout_prefixes"]),
            ("PASS", 19, 1),
        )
        traces["release"][0]["state_hash_known"] = False
        self.assertEqual(compare(ids, predictions, traces)["status"], "FAIL")

    def test_timeout_does_not_excuse_a_different_call_or_equal_length_wrong_hash(self):
        ids, predictions, traces = self.fixtures()
        traces["reference"][0]["timed_out"] = True
        predictions["reference"][0]["state_hash"] = "wrong"
        self.assertEqual(compare(ids, predictions, traces)["status"], "FAIL")
        predictions["reference"][0]["tool_calls"] = [{"tool": "other"}]
        self.assertEqual(compare(ids, predictions, traces)["status"], "FAIL")
        predictions["reference"][0]["tool_calls"] = [{"tool": "one"}]
        self.assertEqual(compare(ids, predictions, traces)["status"], "PASS")

    def test_errors_and_missing_or_reordered_samples_are_not_parity(self):
        ids, predictions, traces = self.fixtures()
        traces["release"][0]["execution_error"] = True
        self.assertEqual(compare(ids, predictions, traces)["status"], "FAIL")
        predictions["release"].reverse()
        with self.assertRaises(ValueError):
            compare(ids, predictions, traces)
        predictions["release"].pop()
        with self.assertRaises(ValueError):
            compare(ids, predictions, traces)


if __name__ == "__main__":
    unittest.main()
