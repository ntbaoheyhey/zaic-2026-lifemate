"""Intake boundaries: audit failures, source leakage and immutable handoffs."""

import argparse
import copy
import gzip
import importlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class SynthIntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        pack = root / "outputs/handoff/v22/synth/pack-v1"
        if not (pack / "synthlib.py").exists():
            raise unittest.SkipTest("Optional portable synthesis pack is absent")
        cls.m = importlib.import_module("c_synth_intake")
        cls.example = cls.m.load_rows(pack / "examples/teammate-format-5.jsonl")[0]

    def rows(self, count=132):
        rows = []
        apps = sorted(self.m.NEW_APPS)
        for i in range(count):
            row = copy.deepcopy(self.example)
            row["id"] = f"fixture-source-{i:04d}"
            row["audio_text"] = f"fixture request {i}"
            row["environment"]["_meta"]["current_time"] = f"fixture-time-{i}"
            row["audio_text_asr"] = f"fixture noisy request {i}"
            row.setdefault("meta", {})["app"] = apps[i % len(apps)]
            rows.append(row)
        return rows

    def test_holdout_stratified_parent_disjoint_order_independent(self):
        rows = self.rows()
        train, hold = self.m.holdout(rows, seed="fixed")
        again_train, again_hold = self.m.holdout(list(reversed(rows)), seed="fixed")
        ids = lambda group: {r["id"] for r in group}
        self.assertEqual(len(hold), 100)
        self.assertFalse(ids(train) & ids(hold))
        self.assertEqual(ids(train), ids(again_train))
        self.assertEqual(ids(hold), ids(again_hold))
        self.assertEqual({self.m.primary_app(r) for r in hold}, self.m.NEW_APPS)
        self.assertEqual(ids(train) | ids(hold), ids(rows))

    def test_holdout_rejects_no_training_rows_or_duplicate_parents(self):
        with self.assertRaises(ValueError):
            self.m.holdout(self.rows(100))
        with self.assertRaises(ValueError):
            self.m.holdout(self.rows(101) + self.rows(1))

    def test_filter_prior_reference_and_leak_content(self):
        rows = self.rows(4)
        rows[2]["audio_text"] = "violet sentinel amber prism cobalt birch"
        detector = (set(), {tuple(rows[2]["audio_text"].split())}, set(), set())
        with patch("c_synth_text_index.difflib.SequenceMatcher.ratio", return_value=0):
            kept, rejected = self.m.filter_candidates(
                rows, [rows[0]], detector, {self.m.normalize(rows[1]["audio_text"])}
            )
        self.assertEqual([r["id"] for r in kept], [rows[3]["id"]])
        self.assertEqual(
            {r["reason"] for r in rejected},
            {"PRIOR_BATCH_DUPLICATE", "TRAINING_POOL_DUPLICATE", "STRICT_LEAK_GUARD"},
        )

    def test_near_duplicate_against_a_prior_noisy_view(self):
        old, near, different = self.rows(3)
        old["audio_text"] = "Tra lịch các chuyến đi cho mình"
        old["audio_text_asr"] = "đặt cho tôi ba vé xe khách từ huế tới đà nẵng ngày mai"
        near["audio_text"] = old["audio_text_asr"] + " nha"
        different["audio_text"] = "xem số dư thẻ giao thông của mình"
        for row in (near, different):
            row.pop("audio_text_asr")
        kept, rejected = self.m.filter_candidates(
            [near, different], [old], (set(), set(), set(), set()), set()
        )
        self.assertEqual([r["id"] for r in kept], [different["id"]])
        self.assertEqual(
            rejected,
            [
                {
                    "id": near["id"],
                    "reason": "PRIOR_BATCH_NEAR_DUPLICATE",
                }
            ],
        )

    def test_archived_sources_keep_clean_and_noisy_dedupe_decisions(self):
        old, repeated, novel = self.rows(3)
        repeated["audio_text"] = old["audio_text_asr"] + " nha"
        repeated.pop("audio_text_asr")
        novel["audio_text"] = "separate copper request"
        novel.pop("audio_text_asr")
        with tempfile.TemporaryDirectory() as folder:
            synth = Path(folder)
            path = synth / "accepted/c01-sources.jsonl"
            self.m.write_rows(path, [old])
            args = ([repeated, novel], (set(), set(), set(), set()), set())
            before = self.m.filter_candidates(
                args[0], list(self.m.iter_sources(synth)), args[1], args[2]
            )
            path.with_suffix(".jsonl.gz").write_bytes(gzip.compress(path.read_bytes()))
            path.unlink()
            after = self.m.filter_candidates(
                args[0], list(self.m.iter_sources(synth)), args[1], args[2]
            )
            self.assertEqual(before, after)
            self.assertEqual([r["id"] for r in after[0]], [novel["id"]])
            self.assertEqual(after[1][0]["reason"], "PRIOR_BATCH_NEAR_DUPLICATE")

    def finalization_fixture(self, root, correct=18):
        m = self.m
        base = root / "outputs/handoff/v22"
        synth = base / "synth"
        target = synth / "staged/b01"
        target.mkdir(parents=True)
        (base / "C").mkdir()
        (synth / "incoming").mkdir()
        (base / "C2A.json").write_text('{"session":"C","notes":[{"id":"preserve"}]}')
        rows = self.rows()
        m.write_rows(target / "candidates.jsonl", rows)
        m.write_rows(target / "source.jsonl", rows)
        selected = rows[:20]
        m.save(
            target / "stage.json",
            {
                "input_sha256": "0" * 64,
                "validation_pins": {"fixture": "pin"},
                "prior_source_pins": {},
                "source_sha256": m.sha(target / "source.jsonl"),
                "candidates_sha256": m.sha(target / "candidates.jsonl"),
                "audit_ids": [r["id"] for r in selected],
                "validator": {"reason_counts": {}},
            },
        )
        m.save(
            target / "audit.json",
            {
                "candidates_sha256": m.sha(target / "candidates.jsonl"),
                "rows": [
                    {
                        "id": r["id"],
                        "fully_right": i < correct,
                        "notes": "Fixture verdict",
                    }
                    for i, r in enumerate(selected)
                ],
            },
        )
        return base, synth, target, rows

    def test_noisy_view_is_deduped_against_train_and_prior_views(self):
        rows = self.rows(3)
        rows[1]["audio_text_asr"] = rows[0]["audio_text_asr"]
        rows[2]["audio_text_asr"] = "known train utterance"
        kept, rejected = self.m.filter_candidates(
            rows[1:],
            [rows[0]],
            (set(), set(), set(), set()),
            {"known train utterance"},
        )
        self.assertFalse(kept)
        self.assertEqual(
            {r["reason"] for r in rejected},
            {"PRIOR_BATCH_DUPLICATE", "TRAINING_POOL_DUPLICATE"},
        )

    def test_finalize_excludes_known_bad_and_keeps_noisy_twins_together(self):
        m = self.m
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            base, synth, target, rows = self.finalization_fixture(root)
            with (
                patch.multiple(m, ROOT=root, BASE=base, SYNTH=synth),
                patch.object(m, "validation_pins", return_value={"fixture": "pin"}),
                patch.object(
                    m, "local_forbidden", return_value=(set(), set(), set(), set())
                ),
            ):
                m.finalize(argparse.Namespace(batch="b01"))
                entry = json.loads((target / "final.json").read_text())
                train = m.load_rows(root / entry["path"])
                held = m.load_rows(root / entry["hold_path"])
                bad = {r["id"] for r in rows[18:20]}
                self.assertEqual(entry["audit"], "18/20")
                self.assertEqual(entry["rows"], 60)
                self.assertEqual(entry["clean"], 30)
                self.assertEqual(entry["noisy"], 30)
                self.assertFalse(
                    {r["parent_id"] for r in train} & {r["parent_id"] for r in held}
                )
                self.assertFalse(bad & {r["parent_id"] for r in train + held})
                self.assertTrue(all("validation_row" in r for r in held))
                self.assertEqual(
                    json.loads((base / "C2A.json").read_text())["notes"],
                    [{"id": "preserve"}],
                )
                before = (base / "C2A.json").read_bytes()
                m.finalize(argparse.Namespace(batch="b01"))
                self.assertEqual(before, (base / "C2A.json").read_bytes())
                (root / entry["path"]).write_text("tampered")
                with self.assertRaisesRegex(ValueError, "artifact changed"):
                    m.finalize(argparse.Namespace(batch="b01"))

    def test_failed_audit_or_changed_validation_never_handed_off(self):
        m = self.m
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            base, synth, _, _ = self.finalization_fixture(root, correct=15)
            with (
                patch.multiple(m, ROOT=root, BASE=base, SYNTH=synth),
                patch.object(m, "validation_pins", return_value={"fixture": "new"}),
                self.assertRaisesRegex(ValueError, "implementation changed"),
            ):
                m.finalize(argparse.Namespace(batch="b01"))
            with (
                patch.multiple(m, ROOT=root, BASE=base, SYNTH=synth),
                patch.object(m, "validation_pins", return_value={"fixture": "pin"}),
                self.assertRaisesRegex(ValueError, "below 18/20"),
            ):
                m.finalize(argparse.Namespace(batch="b01"))
            self.assertFalse((synth / "accepted").exists())
            self.assertTrue((synth / "incoming/FEEDBACK-b01.md").exists())
            self.assertNotIn(
                "synth_batches", json.loads((base / "C2A.json").read_text())
            )

    def test_late_delivery_blocks_finalization_before_any_write(self):
        m = self.m
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            base, synth, target, _ = self.finalization_fixture(root)
            m.write_rows(synth / "accepted/c02-sources.jsonl", self.rows(1))
            before = (base / "C2A.json").read_bytes()
            with (
                patch.multiple(m, ROOT=root, BASE=base, SYNTH=synth),
                patch.object(m, "validation_pins", return_value={"fixture": "pin"}),
                self.assertRaisesRegex(ValueError, "Prior deliveries changed"),
            ):
                m.finalize(argparse.Namespace(batch="b01"))
            self.assertEqual(before, (base / "C2A.json").read_bytes())
            self.assertFalse((target / "final.json").exists())
            self.assertFalse((synth / "accepted/synth-b01-accepted.jsonl").exists())

    def test_staging_checksum_and_malformed_input_leave_no_staged_batch(self):
        m = self.m
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "fixture.jsonl"
            source.write_text("not json\n")
            args = argparse.Namespace(
                input=source,
                batch="b01",
                sha256="0" * 64,
                member=None,
                format="teammate",
                jobs=1,
            )
            with patch.object(m, "SYNTH", root / "synth"):
                with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                    m.stage(args)
                args.sha256 = m.sha(source)
                with self.assertRaises(ValueError):
                    m.stage(args)
                self.assertFalse((root / "synth/staged/b01").exists())


if __name__ == "__main__":
    unittest.main()
