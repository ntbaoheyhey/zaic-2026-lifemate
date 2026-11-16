import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_r5_recipe import complete_groups, select_sources, source_stats


def pair(sid, step, terminal, tokens=100, mode="gold"):
    return {
        "id": f"{sid}:{mode}:{step}",
        "source_id": sid,
        "input_mode": mode,
        "step": step,
        "terminal": terminal,
        "total_tokens": tokens,
    }


class R5RecipeTests(unittest.TestCase):
    def test_no_terminal_only_or_partial_call_trajectories(self):
        rows = [pair("a", 1, True), pair("b", 0, False), pair("b", 2, True)]
        self.assertEqual(complete_groups(rows, {"a": 1, "b": 2}, {"a", "b"}, 100), {})

    def test_one_long_step_drops_whole_source(self):
        rows = [pair("a", 0, False, 101), pair("a", 1, True), pair("b", 0, True)]
        result = complete_groups(rows, {"a": 1, "b": 0}, {"a", "b"}, 100)
        self.assertEqual(set(result), {("b", "gold")})

    def test_excludes_heldout_even_if_complete(self):
        rows = [pair("train", 0, True), pair("held", 0, True)]
        result = complete_groups(rows, {"train": 0}, {"train"}, 100)
        self.assertEqual(set(result), {("train", "gold")})

    def test_duplicate_or_invalid_terminal_fails(self):
        row = pair("a", 0, True)
        with self.assertRaises(ValueError):
            complete_groups([row, row], {"a": 0}, {"a"}, 100)
        with self.assertRaises(ValueError):
            complete_groups([pair("a", 0, False)], {"a": 0}, {"a"}, 100)

    def fixture(self):
        counts = {str(i): 0 if i < 10 else 4 for i in range(100)}
        groups = {(sid, "gold"): [] for sid in counts}
        groups.update({(str(i), "asr"): [] for i in range(28)})
        return groups, counts

    def test_balance_source_labels_not_terminal_pairs(self):
        groups, counts = self.fixture()
        gold, asr, ratio = select_sources(groups, counts, set(counts), count=40)
        self.assertEqual(ratio, 0.1)
        self.assertEqual(source_stats(gold, counts)["no_call_sources"], 4)
        self.assertEqual(
            source_stats(asr, counts),
            {"sources": 20, "no_call_sources": 2, "pairs": 92},
        )
        self.assertTrue(set(asr) <= set(gold))
        self.assertEqual(
            (gold, asr, ratio),
            select_sources(
                dict(reversed(list(groups.items()))), counts, set(counts), count=40
            ),
        )

    def test_only_real_noisy_asr_enters_matched_subset(self):
        groups, counts = self.fixture()
        noisy = set(counts) - {"10", "11"}
        gold, asr, _ = select_sources(groups, counts, noisy, count=40)
        self.assertFalse({"10", "11"} & set(asr))
        self.assertEqual(len(gold), 40)

    def test_insufficient_balanced_sources_fail_without_oversampling(self):
        groups, counts = self.fixture()
        with self.assertRaises(ValueError):
            select_sources(groups, counts, set(counts), count=10)
        with self.assertRaises(ValueError):
            select_sources(
                groups, counts, {sid for sid in counts if counts[sid]}, count=40
            )


if __name__ == "__main__":
    unittest.main()
