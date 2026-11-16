import copy
import unittest

from v13_prepare_render_pair import (
    LENGTHS,
    check_pair,
    check_proof,
    group_original,
    text_sha,
)


class CharacterTokenizer:
    def encode(self, value, **kwargs):
        return [ord(c) for c in value]


def row(
    sid="train_1", step=0, mode="gold", terminal=False, prompt="prefix", target="done"
):
    return {
        "id": f"{sid}:{step}" + (":asr" if mode == "asr" else ""),
        "source_id": sid,
        "step": step,
        "terminal": terminal,
        "controller": "native",
        "input_mode": mode,
        "prompt": prompt,
        "completion": target,
        "prompt_tokens": len(prompt),
        "completion_tokens": len(target),
        "total_tokens": len(prompt) + len(target),
    }


class HistoricalRenderPairTests(unittest.TestCase):
    def test_partial_sources_and_sparse_steps_are_not_completed_or_dropped(self):
        rows = [row(step=2), row(step=0), row(mode="asr", step=4, terminal=True)]
        groups = group_original(rows, {"train_1"})
        self.assertEqual(list(groups["train_1", "gold"]), [2, 0])
        self.assertEqual(list(groups["train_1", "asr"]), [4])
        self.assertEqual(sum(map(len, groups.values())), 3)

    def test_ambiguous_identity_duplicate_and_heldout_are_rejected(self):
        for changes in (
            {"id": "another"},
            {"source_id": "heldout"},
            {"input_mode": "synthetic"},
            {"step": True},
            {"controller": "baseline"},
            {"terminal": 1},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                group_original([{**row(), **changes}], {"train_1"})
        with self.assertRaises(ValueError):
            group_original([row(), row()], {"train_1"})

    def test_only_prompt_selection_may_vary(self):
        old = row()
        changed = row(prompt="longer demonstration prefix")
        check_pair(old, copy.deepcopy(old), changed, CharacterTokenizer())
        for field, value in (
            ("id", "changed"),
            ("step", 1),
            ("terminal", True),
            ("input_mode", "asr"),
            ("source_id", "train_2"),
            ("controller", "baseline"),
            ("completion", "stop"),
            ("extra", "unapproved"),
        ):
            bad = {**changed, field: value}
            with self.subTest(field=field), self.assertRaises(ValueError):
                check_pair(old, old, bad, CharacterTokenizer())
        with self.assertRaises(ValueError):
            check_pair(old, changed, changed, CharacterTokenizer())

    def test_context_reserve_and_target_limit_never_drop_or_truncate(self):
        for candidate in (row(prompt="p" * 16129), row(target="t" * 257)):
            with self.assertRaises(ValueError):
                check_pair(candidate, candidate, candidate, CharacterTokenizer())
        edge = row(prompt="p" * 16128, target="t" * 256)
        check_pair(edge, edge, edge, CharacterTokenizer())

    def test_target_token_identity_and_exact_prefix_are_required(self):
        class ContextTokenizer(CharacterTokenizer):
            def encode(self, value, **kwargs):
                ids = super().encode(value, **kwargs)
                if value.startswith("new") and value.endswith("done"):
                    ids[-1] = 999
                return ids

        old, candidate = row(), row(prompt="new prefix")
        with self.assertRaisesRegex(ValueError, "token IDs differ"):
            check_pair(old, old, candidate, ContextTokenizer())
        bad = {**candidate, "prompt_tokens": 1}
        with self.assertRaises(ValueError):
            check_pair(old, old, bad, CharacterTokenizer())

    def test_reused_gold_proof_binds_bytes_lengths_metadata_and_demo_sources(self):
        original = row()
        proof = {k: original[k] for k in ("id", "step", "terminal", *LENGTHS)}
        proof.update(
            prompt_sha256=text_sha(original["prompt"]),
            completion_sha256=text_sha(original["completion"]),
            demonstration_sources=["train_2"],
        )
        check_proof(original, proof, {"heldout"})
        for changes in (
            {"prompt_sha256": "0" * 64},
            {"completion_sha256": "0" * 64},
            {"terminal": True},
            {"prompt_tokens": 1},
            {"demonstration_sources": ["train_1"]},
            {"demonstration_sources": ["heldout"]},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                check_proof(original, {**proof, **changes}, {"heldout"})


if __name__ == "__main__":
    unittest.main()
