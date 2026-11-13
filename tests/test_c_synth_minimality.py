"""A prior broad result resolves a later exact-name item without another read."""

import copy
import unittest

from c_synth_minimality import prune_multi_item_reads, redundant_multi_item_reads


class MultiItemMinimalityTests(unittest.TestCase):
    def row(self):
        a = {"id": "item-a", "name": "notebook", "price": 1000}
        b = {"id": "item-b", "name": "notebook large", "price": 2000}
        return {
            "meta": {"family": "multi_item", "read_uses": [{"call": 0}, {"call": 2}]},
            "label": {
                "tool_calls": [
                    {"name": "ecommerce.search", "arguments": {"query": "notebook"}},
                    {
                        "name": "ecommerce.add_to_cart",
                        "arguments": {"product_id": "item-a", "quantity": 1},
                    },
                    {
                        "name": "ecommerce.search",
                        "arguments": {"query": "notebook large"},
                    },
                    {
                        "name": "ecommerce.add_to_cart",
                        "arguments": {"product_id": "item-b", "quantity": 2},
                    },
                ],
                "tool_results": [
                    {"ok": True, "products": [a, b]},
                    {"ok": True},
                    {"ok": True, "products": [copy.deepcopy(b)]},
                    {"ok": True},
                ],
            },
            "state_hash_final": "unchanged",
        }

    def test_subset_lookup_is_removed_without_changing_actions_or_input(self):
        row = self.row()
        original = copy.deepcopy(row)
        self.assertEqual(redundant_multi_item_reads(row), [2])
        reduced = prune_multi_item_reads(row)
        self.assertEqual(row, original)
        self.assertEqual(
            reduced["label"]["tool_calls"],
            [row["label"]["tool_calls"][i] for i in [0, 1, 3]],
        )
        self.assertEqual(reduced["state_hash_final"], row["state_hash_final"])
        self.assertEqual(reduced["meta"]["read_uses"], [{"call": 0}])
        self.assertEqual(redundant_multi_item_reads(reduced), [])

    def test_new_changed_or_empty_records_and_other_families_keep_the_lookup(self):
        for replacement in [
            [],
            [{"id": "item-c"}],
            [{"id": "item-b", "name": "notebook large", "price": 3000}],
        ]:
            row = self.row()
            row["label"]["tool_results"][2]["products"] = replacement
            self.assertEqual(redundant_multi_item_reads(row), [])
        row = self.row()
        row["meta"]["family"] = "lookup_act"
        self.assertEqual(redundant_multi_item_reads(row), [])


if __name__ == "__main__":
    unittest.main()
