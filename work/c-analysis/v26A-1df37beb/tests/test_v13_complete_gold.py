import copy
import json
import tempfile
import unittest
from pathlib import Path

from test_v13_prepare_render_pair import row
from v13_complete_gold import (
    extension_plan,
    index_proofs,
    verify_complete,
    write_artifact,
)
from v13_prepare_render_pair import LENGTHS, text_sha


def record(sid, count):
    rows = [row(sid=sid, step=i, terminal=i == count - 1) for i in range(count)]
    proofs = [
        {k: r[k] for k in ("id", "step", "terminal", *LENGTHS)}
        | {
            "prompt_sha256": text_sha(r["prompt"]),
            "completion_sha256": text_sha(r["completion"]),
            "demonstration_sources": ["demo_only"],
        }
        for r in rows
    ]
    return rows, {
        "id": sid,
        "gold_calls": count - 1,
        "arms": {"e5": proofs, "mmr": copy.deepcopy(proofs)},
    }


class CompleteGoldTests(unittest.TestCase):
    def setUp(self):
        self.a, self.pa = record("train_a", 12)
        self.b, self.pb = record("train_b", 1)
        self.allowed = {"train_a", "train_b"}
        self.proofs = index_proofs([self.pa, self.pb], self.allowed)
        self.prefix = [self.a[1], self.a[0], row(sid="train_a", mode="asr", step=5)]
        self.prefixes = {arm: copy.deepcopy(self.prefix) for arm in ("e5", "mmr")}

    def test_append_only_missing_gold_sorted_by_source_and_integer_step(self):
        missing = extension_plan(self.prefixes, self.proofs, self.allowed, {"heldout"})
        self.assertEqual(
            missing, [("train_a", i) for i in range(2, 12)] + [("train_b", 0)]
        )
        self.assertEqual(self.prefixes["e5"], self.prefix)
        self.assertEqual(self.prefixes["mmr"], self.prefix)
        self.assertEqual([p["step"] for p in self.prefix], [1, 0, 5])

    def test_proof_requires_every_eligible_source_exactly_once_and_terminal(self):
        for records in ([self.pa], [self.pa, self.pa, self.pb], [self.pb]):
            with self.subTest(records=len(records)), self.assertRaises(ValueError):
                index_proofs(records, self.allowed)
        for field, value in (
            ("step", 4),
            ("step", True),
            ("id", "other:0"),
            ("terminal", True),
        ):
            bad = copy.deepcopy(self.pa)
            bad["arms"]["e5"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                index_proofs([bad, self.pb], self.allowed)
        bad = copy.deepcopy(self.pb)
        bad["arms"]["mmr"][0]["terminal"] = False
        with self.assertRaises(ValueError):
            index_proofs([self.pa, bad], self.allowed)

    def test_prefix_target_metadata_order_or_prompt_drift_rejected(self):
        for field, value in (
            ("completion", "rewritten"),
            ("terminal", True),
            ("prompt", "drift"),
            ("id", "bad"),
        ):
            bad = copy.deepcopy(self.prefixes)
            bad["mmr"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                extension_plan(bad, self.proofs, self.allowed, set())
        bad = copy.deepcopy(self.prefixes)
        bad["mmr"][0], bad["mmr"][1] = bad["mmr"][1], bad["mmr"][0]
        with self.assertRaises(ValueError):
            extension_plan(bad, self.proofs, self.allowed, set())

    def test_missing_duplicate_or_leaked_gold_step_rejected(self):
        complete = self.prefix + self.a[2:] + self.b
        verify_complete(complete, "e5", self.proofs, self.allowed, set())
        for rows in (complete[:-1], complete + [self.b[0]], complete[1:]):
            with self.assertRaises(ValueError):
                verify_complete(rows, "e5", self.proofs, self.allowed, set())
        with self.assertRaises(ValueError):
            verify_complete(complete, "e5", self.proofs, self.allowed, {"demo_only"})
        self_demo = copy.deepcopy(self.proofs)
        self_demo["train_a"]["e5"][3]["demonstration_sources"] = ["train_a"]
        with self.assertRaises(ValueError):
            verify_complete(complete, "e5", self_demo, self.allowed, set())

    def test_prefix_excluded_source_and_duplicate_are_rejected(self):
        for prefix in (
            self.prefix + [self.prefix[0]],
            self.prefix + [row(sid="heldout")],
        ):
            with self.assertRaises(ValueError):
                extension_plan(
                    {"e5": prefix, "mmr": prefix},
                    self.proofs,
                    self.allowed,
                    {"heldout"},
                )

    def test_output_preserves_bytes_including_unusual_json_spacing_and_asr(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prefix, output = root / "prefix.jsonl", root / "full.jsonl"
            raw = b'{ "id" : "asr", "completion": "\\u0111" }\n'
            prefix.write_bytes(raw)
            write_artifact(prefix, self.b, output)
            self.assertTrue(output.read_bytes().startswith(raw))
            self.assertEqual(prefix.read_bytes(), raw)
            rows = [json.loads(line) for line in output.read_text().splitlines()]
            self.assertEqual(rows[1], self.b[0])
            original = output.read_bytes()
            with self.assertRaises(FileExistsError):
                write_artifact(prefix, [], output)
            self.assertEqual(output.read_bytes(), original)

    def test_unterminated_prefix_cannot_silently_join_first_new_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prefix, output = root / "prefix.jsonl", root / "full.jsonl"
            prefix.write_text('{"old":true}')
            with self.assertRaisesRegex(ValueError, "newline"):
                write_artifact(prefix, self.b, output)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
