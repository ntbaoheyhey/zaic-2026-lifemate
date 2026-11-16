import copy
import unittest
from collections import Counter

from v26_g1_pack import apportion, select_mix


class G1MixTest(unittest.TestCase):
    def pools(self):
        replay = []
        for dataset, count in [
            ("GOLD_ALL", 100),
            ("NOISY_ALL", 100),
            ("REPLAY_PUBLIC", 30),
            ("REPLAY_MASKED", 20),
        ]:
            replay.extend(
                {
                    "id": f"{dataset}:{i}",
                    "parent_id": str(i),
                    "kind": "gold" if dataset == "GOLD_ALL" else "other",
                    "dataset": dataset,
                }
                for i in range(count)
            )
        return {
            "F4_REPLAY": replay,
            **{
                kind: [{"id": f"{kind}:{i}", "parent_id": str(i)} for i in range(100)]
                for kind in ["T1", "T2", "T4"]
            },
            "T3": [{"id": f"T3:{i}", "parent_id": str(i)} for i in range(20)],
        }

    def test_exact_shares_and_no_t2_in_ablation(self):
        for arm, share in [("G1a", 30), ("G1b", 30), ("G1e", 50)]:
            selected, receipt = select_mix(self.pools(), arm, 100)
            counts = Counter(k for k, _ in selected)
            self.assertEqual(counts["F4_REPLAY"], 100 - share)
            self.assertEqual(sum(receipt["g1_by_type"].values()), share)
            self.assertEqual(len(selected), 100)
            if arm == "G1b":
                self.assertEqual(counts["T2"], 0)

    def test_relative_dates_are_exactly_one_extra_selected_gold_copy(self):
        pools = self.pools()
        before = copy.deepcopy(pools)
        rows, _ = select_mix(pools, "G1a", 100)
        relative = {r["parent_id"] for r in pools["T3"]}
        gold = {
            r["parent_id"]
            for k, r in rows
            if k == "F4_REPLAY"
            and r["dataset"] == "GOLD_ALL"
            and r["parent_id"] in relative
        }
        extra = [r["parent_id"] for k, r in rows if k == "T3"]
        self.assertEqual(set(extra), gold)
        self.assertEqual(len(extra), len(gold))
        self.assertEqual(pools, before)

    def test_seed_and_parent_controls_keep_identical_selected_data(self):
        first, _ = select_mix(self.pools(), "G1a", 100)
        for name in ["G1c", "G1d"]:
            rows, _ = select_mix(self.pools(), name, 100)
            self.assertEqual(rows, first)

    def test_replay_ratios_round_without_changing_count(self):
        result = apportion(70, {"a": 100, "b": 100, "c": 30, "d": 20})
        self.assertEqual(sum(result.values()), 70)
        self.assertEqual(result["a"], result["b"])


if __name__ == "__main__":
    unittest.main()
