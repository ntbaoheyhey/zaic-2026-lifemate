import copy
import os
import unittest
from pathlib import Path

from lifemate.data import load_runtime
from scripts.diagnose_v10 import classify, oracle_args, oracle_names, selected


@unittest.skipUnless(
    os.environ.get("LIFEMATE_DATA_ROOT"), "Requires official train kit"
)
class DiagnosticCanonicalTests(unittest.TestCase):
    def test_official_state_hash_excludes_text_meta_live_apps(self):
        runtime = load_runtime(Path(os.environ["LIFEMATE_DATA_ROOT"]), "train")
        a = {
            "_meta": {"id": "a"},
            "weather": {"temperature": 20},
            "notes": {"notes": [{"id": "n1", "title": "a", "content": "b"}]},
        }
        b = {
            "_meta": {"id": "b"},
            "weather": {"temperature": 30},
            "notes": {"notes": [{"id": "n1", "title": "c", "content": "d"}]},
        }
        self.assertEqual(runtime.state_hash(a), runtime.state_hash(b))
        b["notes"]["notes"][0]["id"] = "n2"
        self.assertNotEqual(runtime.state_hash(a), runtime.state_hash(b))

    def test_canonical_scalar_order_and_unit_spacing(self):
        runtime = load_runtime(Path(os.environ["LIFEMATE_DATA_ROOT"]), "train")
        a = {"app": {"unit_value": " 700 CM ", "tags": ["B", "A"]}}
        b = {"app": {"unit_value": "700cm", "tags": ["a", "b"]}}
        self.assertEqual(runtime.state_hash(a), runtime.state_hash(b))


class DiagnosticTests(unittest.TestCase):
    def test_oracle_arguments_preserves_order_count_and_input(self):
        pred = [
            {"name": "x", "arguments": {"v": 0}},
            {"name": "y", "arguments": {}},
            {"name": "x", "arguments": {"v": 1}},
        ]
        gold = [
            {"name": "x", "arguments": {"v": 5}},
            {"name": "x", "arguments": {"v": 6}},
        ]
        before = copy.deepcopy(pred)
        result = oracle_args(pred, gold)
        self.assertEqual([p["name"] for p in result], ["x", "y", "x"])
        self.assertEqual([p["arguments"] for p in result], [{"v": 5}, {}, {"v": 6}])
        self.assertEqual(pred, before)

    def test_oracle_name_does_not_fix_arguments_or_remove_extra_calls(self):
        pred = [{"name": "x", "arguments": {"v": 0}}, {"name": "x", "arguments": {}}]
        result = oracle_names(pred, [{"name": "y", "arguments": {"v": 5}}])
        self.assertEqual(result, [{"name": "y", "arguments": {"v": 0}}, pred[1]])

    def test_partition_guard_blocks_reserved_data(self):
        for partition in ("dev-B", "validation", "public_test"):
            with self.assertRaises(ValueError):
                selected("does-not-exist", partition)

    def test_labels_distinguish_missing_read_and_arguments(self):
        catalog = {
            "read": {
                "kind": "read",
                "parameters": {"properties": {"id": {"x-ref": "entity"}}},
            }
        }
        pred = [{"name": "write", "arguments": {}}]
        gold = [{"name": "read", "arguments": {"id": "a"}}, *pred]
        detail = {"score": 0, "hash_valid": True}
        self.assertEqual(classify(pred, gold, detail, catalog)[0], "missing_read")
        wrong = [{"name": "read", "arguments": {"id": "b"}}, *pred]
        self.assertEqual(
            classify(wrong, gold, detail, catalog), ("wrong_argument", "entity")
        )


if __name__ == "__main__":
    unittest.main()
