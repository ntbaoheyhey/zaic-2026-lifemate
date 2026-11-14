"""Public comparator tests use invented IDs and calls, never test examples."""

import copy
import unittest

from public_diff import metrics, pairwise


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

    def test_all_transitions_are_directional_and_partition_groups(self):
        call = {"name": "invented.save", "arguments": {"value": 7}}
        ask = {"name": "sys.ask_missing_info", "arguments": {"question": "Fixture?"}}
        states = {"act": [call], "ask": [call, ask], "empty": []}
        candidate, reference, groups = [], [], {}
        for group in ("new_apps", "old_apps_only"):
            for before, first in states.items():
                for after, last in states.items():
                    sid = f"invented-{group}-{before}-{after}"
                    groups[sid] = group
                    reference.append({"id": sid, "tool_calls": first})
                    candidate.append({"id": sid, "tool_calls": last})
        result = metrics(candidate, reference, groups)
        self.assertEqual(set(result["transitions"].values()), {2})
        self.assertEqual(sum(result["transitions"].values()), 18)
        for value in result["by_group"].values():
            self.assertEqual(set(value["transitions"].values()), {1})
            self.assertEqual(value["asks"], 3)
        with self.assertRaises(ValueError):
            metrics(candidate, reference, {**groups, "extra": "new_apps"})

    def test_pairwise_thresholds_symmetry_and_call_order(self):
        def file(sha, identical):
            return {
                "file": sha + ".jsonl",
                "sha256": sha,
                "rows": [
                    {
                        "id": f"invented-{i}",
                        "tool_calls": [
                            {
                                "name": "invented.save",
                                "arguments": {"value": 0 if i < identical else sha},
                            }
                        ],
                    }
                    for i in range(100)
                ],
            }

        files = [
            file("base", 100),
            file("u79", 79),
            file("u80", 80),
            file("s96", 96),
            file("s97", 97),
        ]
        table, flags = pairwise(files, {"s96", "s97"})
        self.assertEqual({x["sha256"] for x in flags["base"]}, {"u80", "s97"})
        for first in table:
            self.assertEqual(table[first][first], 100)
            for second in table:
                self.assertEqual(table[first][second], table[second][first])
        alias = {**files[0], "file": "alias.jsonl"}
        self.assertEqual(pairwise(files + [alias], {"s96", "s97"})[0], table)
        with self.assertRaises(ValueError):
            pairwise(files + [{**files[0], "rows": files[1]["rows"]}], set())
        with self.assertRaises(ValueError):
            pairwise([files[0], {**files[1], "rows": files[1]["rows"][:-1]}], set())
        first = {
            "file": "first",
            "sha256": "first",
            "rows": [{"id": "invented", "tool_calls": [{"name": "a"}, {"name": "b"}]}],
        }
        second = {
            "file": "second",
            "sha256": "second",
            "rows": [{"id": "invented", "tool_calls": [{"name": "b"}, {"name": "a"}]}],
        }
        self.assertEqual(pairwise([first, second], set())[0]["first"]["second"], 0)


if __name__ == "__main__":
    unittest.main()
