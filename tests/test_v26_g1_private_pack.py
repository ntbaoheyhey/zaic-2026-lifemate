import copy
import unittest
from collections import Counter

import test_v26_g1_pack as mix_fixtures
from v26_g1_private_pack import select_private_mix


class PrivateMixTests(unittest.TestCase):
    def test_exact_shares_private_noise_and_relative_dates_without_mutation(self):
        pools = mix_fixtures.G1MixTest().pools()
        private = [
            {"id": f"private:{kind}:{i}", "kind": kind, "parent_id": f"invented:{i}"}
            for kind in ("T1", "T4")
            for i in range(30)
        ]
        before = copy.deepcopy([pools, private])
        selected, receipt = select_private_mix(pools, private, 100)
        counts = Counter(k for k, _ in selected)
        self.assertEqual(counts["F4_REPLAY"], 55)
        self.assertEqual(counts["PRIVATE"], 15)
        self.assertEqual(sum(receipt["g1_by_type"].values()), 30)
        self.assertEqual(sum(receipt["private_by_type"].values()), 15)
        relative = {r["parent_id"] for r in pools["T3"]}
        selected_gold = {
            r["parent_id"]
            for k, r in selected
            if k == "F4_REPLAY" and r["kind"] == "gold" and r["parent_id"] in relative
        }
        self.assertEqual(
            {r["parent_id"] for k, r in selected if k == "T3"}, selected_gold
        )
        self.assertEqual([pools, private], before)
        self.assertEqual(select_private_mix(pools, private, 100)[0], selected)

    def test_insufficient_private_rows_fail_without_replacement_or_share_change(self):
        with self.assertRaises(ValueError):
            select_private_mix(mix_fixtures.G1MixTest().pools(), [], 100)
        with self.assertRaises(ValueError):
            select_private_mix(mix_fixtures.G1MixTest().pools(), [], 101)


if __name__ == "__main__":
    unittest.main()
