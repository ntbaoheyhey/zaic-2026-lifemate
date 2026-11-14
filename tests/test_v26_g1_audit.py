"""Leak-gate regressions use invented words and synthetic provenance receipts."""

import copy
import json
import tempfile
import unicodedata
import unittest
from pathlib import Path

from scripts.v26_g1_audit import (
    audit_errors,
    corpus_index,
    fivegrams,
    public_texts,
    read_exceptions,
    scan_rows,
    sha,
    source_hash,
    span_matches,
)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def write_rows(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in values))


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data, self.bus, self.kaggle, self.errors = [
            self.root / name for name in ("data", "bus", "kaggle", "errors")
        ]
        self.ids = ["train_" + str(i) for i in (1, 2)]
        self.clips = [f"audio/{sid}/current.wav" for sid in self.ids]
        self.gold = "invented red copper ball"
        self.noisy = "invented blue copper ball"
        write_rows(
            self.data / "train/train.jsonl",
            [
                {
                    "id": sid,
                    "audio": clip,
                    "audio_text": self.gold,
                    "label": {},
                    "history": [],
                }
                for sid, clip in zip(self.ids, self.clips)
            ],
        )
        self.inputs = {"train/train.jsonl": sha(self.data / "train/train.jsonl")}
        self.b2a, self.error_rows, self.clip_rows = {}, [], []
        self.filenames = []
        for name, filename, key in [
            ("W-PM", "asr-crossfit-wpm-transcripts.jsonl", "crossfit_transcripts_wpm"),
            ("ASR2", "asr-crossfit-transcripts.jsonl", "crossfit_transcripts"),
        ]:
            self.filenames.append(filename)
            records = [
                {
                    "source_id": sid,
                    "clip": clip,
                    "turn": "current",
                    "fold": fold,
                    "text": self.noisy if fold == 0 else self.gold,
                }
                for fold, (sid, clip) in enumerate(zip(self.ids, self.clips))
            ]
            write_rows(self.bus / filename, records)
            self.inputs[filename] = sha(self.bus / filename)
            pin = {
                "status": "READY",
                "source_disjoint": True,
                "fixed_epoch_without_fold_selection": True,
                "transcripts_sha256": self.inputs[filename],
                "job": name,
                "epochs": 1,
                "fold_files_sha256": {},
            }
            for fold in (0, 1):
                directory = (
                    self.kaggle / name / "collected/asr-followup" / f"fold{fold}"
                )
                write_json(
                    directory / "identity.json",
                    {
                        "mode": "crossfit",
                        "fold": fold,
                        "epochs": 1,
                        "evaluation_sources_sha256": source_hash([self.ids[fold]]),
                        "train_sources_sha256": source_hash([self.ids[1 - fold]]),
                        "train_clips": 1,
                        "dev_clips": 1,
                    },
                )
                write_json(directory / "complete.json", {"complete": True})
                write_rows(directory / "epoch-01-transcripts.jsonl", [records[fold]])
                pin["fold_files_sha256"][str(fold)] = {
                    p.name: sha(p) for p in directory.iterdir()
                }
                self.clip_rows.append(
                    {
                        "asr_source": name,
                        "clip": self.clips[fold],
                        "errors": int(fold == 0),
                    }
                )
            self.b2a[key] = pin
            self.error_rows.append(
                {
                    "asr_source": name,
                    "source_id": self.ids[0],
                    "clip": self.clips[0],
                    "turn": "current",
                    "fold": 0,
                    "gold_tokens": [1, 2],
                    "gold_chars": [9, 12],
                    "gold_span": "red",
                    "asr_tokens": [1, 2],
                    "asr_chars": [9, 13],
                    "asr_span": "blue",
                    "class": "other_errors",
                }
            )
        self.pin_outputs()

    def pin_outputs(self):
        write_json(self.bus / "B2A.json", self.b2a)
        write_rows(self.errors / "error-table.jsonl", self.error_rows)
        write_rows(self.errors / "clip-stats.jsonl", self.clip_rows)
        write_json(
            self.errors / "error-stats.json",
            {
                "inputs_sha256": self.inputs,
                "outputs_sha256": {
                    p: sha(self.errors / p)
                    for p in ("error-table.jsonl", "clip-stats.jsonl")
                },
                "errors": 2,
                "exclusive_class_counts": {"other_errors": 2},
            },
        )
        write_json(
            self.bus / "A2C.json",
            {
                "g1_error_table_ready": {
                    "stats_sha256": sha(self.errors / "error-stats.json"),
                    "error_table_sha256": sha(self.errors / "error-table.jsonl"),
                }
            },
        )

    def audit(self):
        return audit_errors(self.data, self.bus, self.kaggle, self.errors)

    def test_valid_crossfit_is_component_pass_only(self):
        result = self.audit()
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["error_rows"], 2)
        self.assertFalse(result["final_g1_go"])

    def test_changed_error_bytes_fail_pin(self):
        with (self.errors / "error-table.jsonl").open("a") as f:
            f.write("\n")
        with self.assertRaisesRegex(ValueError, "handoff hash mismatch"):
            self.audit()

    def test_false_gold_span_identifies_offending_line(self):
        self.error_rows[0]["gold_span"] = "invented"
        self.pin_outputs()
        result = self.audit()
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["offending_rows"][0]["line"], 1)
        self.assertNotIn("invented", json.dumps(result))

    def test_unknown_source_id_in_error_is_rejected(self):
        self.error_rows[0]["source_id"] = "unlisted"
        self.pin_outputs()
        self.assertEqual(self.audit()["status"], "FAIL")

    def test_unknown_clip_in_error_is_rejected(self):
        self.error_rows[0]["clip"] = "audio/unlisted/current.wav"
        self.clip_rows[0]["clip"] = "audio/unlisted/current.wav"
        self.pin_outputs()
        with self.assertRaisesRegex(ValueError, "Invalid clip-stat key"):
            self.audit()

    def test_forged_disjoint_claim_fails_actual_identity(self):
        directory = self.kaggle / "W-PM/collected/asr-followup/fold0"
        identity = json.loads((directory / "identity.json").read_text())
        identity["train_sources_sha256"] = identity["evaluation_sources_sha256"]
        write_json(directory / "identity.json", identity)
        self.b2a["crossfit_transcripts_wpm"]["fold_files_sha256"]["0"][
            "identity.json"
        ] = sha(directory / "identity.json")
        self.pin_outputs()
        with self.assertRaisesRegex(ValueError, "source-disjoint"):
            self.audit()

    def test_aggregate_must_match_raw_fold_text(self):
        path = self.bus / self.filenames[0]
        records = [json.loads(line) for line in path.read_text().splitlines()]
        records[0]["text"] = "replaced transcript"
        write_rows(path, records)
        self.inputs[self.filenames[0]] = sha(path)
        self.b2a["crossfit_transcripts_wpm"]["transcripts_sha256"] = sha(path)
        self.pin_outputs()
        with self.assertRaisesRegex(ValueError, "differs from pinned raw fold"):
            self.audit()

    def test_crossfit_duplicate_clip_is_rejected(self):
        path = self.bus / self.filenames[0]
        records = [json.loads(line) for line in path.read_text().splitlines()]
        records[1] = copy.deepcopy(records[0])
        write_rows(path, records)
        self.inputs[self.filenames[0]] = sha(path)
        self.b2a["crossfit_transcripts_wpm"]["transcripts_sha256"] = sha(path)
        self.pin_outputs()
        with self.assertRaisesRegex(ValueError, "duplicate cross-fit clip"):
            self.audit()

    def test_span_offsets_unicode_and_empty_insertions(self):
        text = unicodedata.normalize("NFD", "café red")
        self.assertTrue(span_matches(text, [0, 1], [0, 4], "café"))
        self.assertTrue(span_matches(text, [1, 1], [5, 5], ""))
        self.assertFalse(span_matches(text, [-1, 1], [0, 4], "café"))
        self.assertFalse(span_matches(text, [True, 1], [0, 4], "café"))

    def test_integer_history_turn_is_verified_against_original_clip(self):
        train_path = self.data / "train/train.jsonl"
        train = [json.loads(line) for line in train_path.read_text().splitlines()]
        clip = f"audio/{self.ids[0]}/history.wav"
        train[0]["history"] = [{"role": "user", "audio": clip, "audio_text": self.gold}]
        write_rows(train_path, train)
        self.inputs["train/train.jsonl"] = sha(train_path)
        for name, filename, key in [
            ("W-PM", self.filenames[0], "crossfit_transcripts_wpm"),
            ("ASR2", self.filenames[1], "crossfit_transcripts"),
        ]:
            path = self.bus / filename
            records = [json.loads(line) for line in path.read_text().splitlines()]
            records.append(
                {
                    "clip": clip,
                    "source_id": self.ids[0],
                    "turn": 0,
                    "fold": 0,
                    "text": self.gold,
                }
            )
            write_rows(path, records)
            self.inputs[filename] = sha(path)
            pin = self.b2a[key]
            pin["transcripts_sha256"] = sha(path)
            for fold in (0, 1):
                directory = (
                    self.kaggle / name / "collected/asr-followup" / f"fold{fold}"
                )
                write_rows(
                    directory / "epoch-01-transcripts.jsonl",
                    [r for r in records if r["fold"] == fold],
                )
                identity = json.loads((directory / "identity.json").read_text())
                identity.update(
                    train_clips=1 if fold == 0 else 2, dev_clips=2 if fold == 0 else 1
                )
                write_json(directory / "identity.json", identity)
                pin["fold_files_sha256"][str(fold)] = {
                    p.name: sha(p) for p in directory.iterdir()
                }
            self.clip_rows.append({"asr_source": name, "clip": clip, "errors": 0})
        self.pin_outputs()
        self.assertEqual(self.audit()["status"], "PASS")

    def test_argument_annotations_must_match_gold_call_and_clip(self):
        path = self.data / "train/train.jsonl"
        records = [json.loads(line) for line in path.read_text().splitlines()]
        records[0]["label"]["tool_calls"] = [
            {"name": "fixture.search", "arguments": {"query": "red"}}
        ]
        write_rows(path, records)
        self.inputs["train/train.jsonl"] = sha(path)
        self.error_rows[0]["argument_matches"] = [
            {
                "call_index": 0,
                "tool": "fixture.search",
                "field": "query",
                "value": "red",
                "tokens": [1, 2],
            }
        ]
        self.pin_outputs()
        self.assertEqual(self.audit()["status"], "PASS")
        self.error_rows[0]["argument_matches"][0]["value"] = "fabricated"
        self.pin_outputs()
        self.assertEqual(self.audit()["status"], "FAIL")


class FivegramTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.public = "public_" + str(1)
        self.phrase = "invented copper otters carry lanterns"

    def test_only_public_asr_is_extracted(self):
        row = {"id": "train_" + str(1), "asr_segments": [{"text": self.phrase}]}
        self.assertEqual(list(public_texts(row)), [])
        row["id"] = self.public
        self.assertEqual(list(public_texts(row)), [self.phrase])
        self.assertEqual(
            list(
                public_texts(
                    {"clip": f"audio/{self.public}/current.wav", "text": self.phrase}
                )
            ),
            [self.phrase],
        )

    def test_environment_values_and_keys_are_scanned(self):
        trace_root, env = self.root / "traces", self.root / "env"
        write_rows(
            trace_root / "public.traces.jsonl",
            [{"id": self.public, "asr_segments": [{"text": self.phrase}]}],
        )
        another = "fictional amber foxes lift ladders"
        write_json(env / "state.json", {another: "imaginary silver gulls paint doors"})
        (env / ".DS_Store").write_bytes(b"invented Finder metadata")
        corpus, evidence = corpus_index([trace_root], env)
        self.assertTrue(fivegrams(self.phrase) <= corpus)
        self.assertTrue(fivegrams(another) <= corpus)
        self.assertTrue(fivegrams("imaginary silver gulls paint doors") <= corpus)
        self.assertEqual(evidence["environment_files"], 1)
        self.assertEqual(evidence["ignored_finder_metadata_files"], 1)
        self.assertNotIn(self.phrase, json.dumps(evidence))

    def test_no_train_exemption_and_no_public_words_in_report(self):
        path = self.root / "train-rows.jsonl"
        write_rows(path, [{"source_id": "train_" + str(1), "text": self.phrase}])
        report = scan_rows([path], fivegrams(self.phrase), {})[0]
        self.assertEqual(report["nonexempt_row_fivegram_matches"], 1)
        self.assertEqual(report["offending_rows"], [{"line": 1, "fivegrams": 1}])
        self.assertNotIn(self.phrase, json.dumps(report))

    def test_explicit_generic_exemption_is_counted(self):
        path, exceptions = self.root / "rows.jsonl", self.root / "exceptions.json"
        write_rows(path, [{"text": self.phrase}])
        write_json(
            exceptions,
            [
                {
                    "phrase": self.phrase,
                    "status": "APPROVED_GENERIC",
                    "reason": "Invented test fixture only",
                }
            ],
        )
        allowed, entries = read_exceptions(exceptions)
        report = scan_rows([path], fivegrams(self.phrase), allowed)[0]
        self.assertEqual(report["raw_row_fivegram_matches"], 1)
        self.assertEqual(report["generic_row_fivegram_matches"], 1)
        self.assertEqual(report["nonexempt_row_fivegram_matches"], 0)
        self.assertEqual(len(entries), 1)

    def test_unreviewed_or_broad_exception_is_rejected(self):
        path = self.root / "exceptions.json"
        for value in [
            {"phrase": self.phrase, "reason": "missing status"},
            {
                "phrase": self.phrase + " daily",
                "reason": "too broad",
                "status": "APPROVED_GENERIC",
            },
        ]:
            write_json(path, [value])
            with self.assertRaises(ValueError):
                read_exceptions(path)

    def test_strings_are_scanned_individually(self):
        path = self.root / "rows.jsonl"
        write_rows(
            path, [{"first": "invented copper otters", "second": "carry lanterns"}]
        )
        self.assertFalse(
            scan_rows([path], fivegrams(self.phrase), {})[0]["offending_rows"]
        )

    def test_empty_comparison_or_training_input_fails(self):
        empty = self.root / "empty"
        empty.mkdir()
        with self.assertRaisesRegex(ValueError, "Empty public comparison"):
            corpus_index([empty], empty)
        path = self.root / "rows.jsonl"
        path.write_text("")
        with self.assertRaisesRegex(ValueError, "Empty G1"):
            scan_rows([path], fivegrams(self.phrase), {})

    def test_unicode_casefold_and_punctuation(self):
        text = "CAFÉ, copper otters carry lanterns"
        self.assertEqual(
            fivegrams(text), fivegrams(unicodedata.normalize("NFD", text.lower()))
        )


if __name__ == "__main__":
    unittest.main()
