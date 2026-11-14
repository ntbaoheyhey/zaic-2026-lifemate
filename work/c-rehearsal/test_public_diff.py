"""Public comparator tests use invented IDs and calls, never test examples."""

import copy
import unittest

from public_diff import metrics


class PublicDiffTests(unittest.TestCase):
    def test_twin_groups_and_empty_transitions_are_independent_of_best(self):
        call = {"name": "invented.save", "arguments": {"value": 7}}
        ask = {"name": "sys.ask_missing_info", "arguments": {"question": "Fixture?"}}
        candidate = [
            {"id": "fixture-a", "tool_calls": [call]},
            {"id": "fixture-b", "tool_calls": []},
            {"id": "fixture-c", "tool_calls": [ask]},
        ]
        twin = [
            {"id": "fixture-a", "tool_calls": []},
            {"id": "fixture-b", "tool_calls": [call]},
            {"id": "fixture-c", "tool_calls": [ask]},
        ]
        original = copy.deepcopy([candidate, twin])
        groups = {
            "fixture-a": "new_apps",
            "fixture-b": "new_apps",
            "fixture-c": "old_apps_only",
        }
        result = metrics(candidate, twin, groups)
        self.assertEqual(result["identical_pct"], 33.3333)
        self.assertEqual(result["by_group"]["new_apps"]["empty_to_nonempty"], 1)
        self.assertEqual(result["by_group"]["new_apps"]["nonempty_to_empty"], 1)
        self.assertEqual(result["by_group"]["old_apps_only"]["identical_pct"], 100.0)
        self.assertEqual(result["asks"], 1)
        self.assertEqual([candidate, twin], original)
        with self.assertRaises(ValueError):
            metrics(candidate, twin[:-1], groups)


if __name__ == "__main__":
    unittest.main()
