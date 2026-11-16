import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_trajectories import step_examples
from render_fewshot_training import asr_training_exposures, render_source
from test_trajectories import Environment, Tokenizer, fixture, replay

from lifemate.fewshot import FewShotBank


class CountingTokenizer(Tokenizer):
    def apply_chat_template(self, messages, **kwargs):
        text = super().apply_chat_template(messages, **kwargs)
        return self.encode(text) if kwargs.get("tokenize") else text


class FewShotTrainingTests(unittest.TestCase):
    def test_asr_weighting_preserves_targets_sources_and_heldout(self):
        rows = [
            {"id": "g", "source_id": "a", "input_mode": "gold", "completion": "gold"},
            {"id": "a", "source_id": "b", "input_mode": "asr", "completion": "asr"},
        ]
        before = copy.deepcopy(rows)
        weighted = asr_training_exposures(rows, "train", 4)
        self.assertEqual(rows, before)
        self.assertEqual(weighted[:2], rows)
        self.assertEqual(len(weighted), 5)
        self.assertEqual(len({row["id"] for row in weighted}), 5)
        for row in weighted[2:]:
            self.assertEqual({**row, "id": "a"}, rows[1])
        self.assertEqual(asr_training_exposures(rows, "train-heldout", 4), rows)
        with self.assertRaises(ValueError):
            asr_training_exposures(rows, "dev-A", 4)
        with self.assertRaises(ValueError):
            asr_training_exposures(rows, "train", True)
        with self.assertRaises(ValueError):
            asr_training_exposures(
                rows + [{**rows[0], "id": "a:asr-copy-2"}], "train", 4
            )

    def prepare(self, target="FUTURE_TARGET_SENTINEL"):
        row, catalog = fixture()
        row["label"]["tool_calls"] = [
            {"name": "notes.write", "arguments": {"text": target}}
        ]
        trajectory = replay(row, catalog, lambda _: Environment())
        bank = FewShotBank.__new__(FewShotBank)
        bank.pin = {"synthetic": True}
        bank.examples = [
            {
                "id": ident,
                "apps": ["notes"],
                "tool_names": [],
                "reference_tokens": 1,
                "messages": [
                    {"role": "user", "content": "Independent example"},
                    {"role": "assistant", "content": "Done"},
                ],
            }
            for ident in [row["id"], "other-a", "other-b"]
        ]
        tokenizer = CountingTokenizer()
        prior = {
            r["step"]: r
            for r in step_examples(trajectory, catalog, "native", tokenizer)
        }
        return trajectory, catalog, bank, tokenizer, prior

    def test_targets_unchanged_self_excluded_and_future_label_not_in_prompt(self):
        trajectory, catalog, bank, tokenizer, prior = self.prepare()
        before = copy.deepcopy(trajectory)
        result = list(
            render_source(trajectory, catalog, tokenizer, bank, "gold", prior)
        )
        self.assertEqual(trajectory, before)
        self.assertEqual(len(result), 2)
        for row, selected in result:
            self.assertEqual(row["completion"], prior[row["step"]]["completion"])
            self.assertNotIn(trajectory["id"], selected["source_ids"])
            self.assertEqual(selected["examples"], 2)
            self.assertLessEqual(selected["additional_tokens"], 2048)
        self.assertNotIn("FUTURE_TARGET_SENTINEL", result[0][0]["prompt"])
        self.assertIn("FUTURE_TARGET_SENTINEL", result[0][0]["completion"])

    def test_current_target_cannot_change_selection_or_prefix(self):
        first = self.prepare("FIRST_LABEL")
        second = self.prepare("DIFFERENT_FUTURE_LABEL")
        a = next(
            render_source(first[0], first[1], first[3], first[2], "gold", first[4])
        )
        b = next(
            render_source(second[0], second[1], second[3], second[2], "gold", second[4])
        )
        self.assertEqual(a[0]["prompt"], b[0]["prompt"])
        self.assertEqual(a[1]["source_ids"], b[1]["source_ids"])

    def test_cached_target_or_prefix_drift_fails_closed(self):
        trajectory, catalog, bank, tokenizer, prior = self.prepare()
        prior[0]["prompt"] += "untracked change"
        with self.assertRaisesRegex(ValueError, "reproduced exactly"):
            list(render_source(trajectory, catalog, tokenizer, bank, "gold", prior))

    def test_asr_aware_render_changes_prompt_but_not_targets_or_cached_reference(self):
        from lifemate.native_agent import SYSTEM_ASR_AWARE

        trajectory, catalog, bank, tokenizer, prior = self.prepare()
        unchanged = copy.deepcopy(prior)
        result = list(
            render_source(
                trajectory,
                catalog,
                tokenizer,
                bank,
                "gold",
                prior,
                asr_aware_prompt=True,
            )
        )
        self.assertEqual(prior, unchanged)
        for row, selected in result:
            self.assertIn(SYSTEM_ASR_AWARE, row["prompt"])
            self.assertEqual(row["completion"], prior[row["step"]]["completion"])
            self.assertNotIn(trajectory["id"], selected["source_ids"])


if __name__ == "__main__":
    unittest.main()
