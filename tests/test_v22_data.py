import copy
import json
import tempfile
import unittest
from pathlib import Path

from v21_noise import CURRENT_PREFIX
from v22_data import digest, noisy_view, transcripts_for, validate_sources


class V22DataTests(unittest.TestCase):
    def test_wpm_ready_takes_precedence_without_blocking_current_crossfit(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            bus = repo / "outputs/handoff/v22"
            bus.mkdir(parents=True)
            records = {}
            for name, text in (("ASR2", "old noise"), ("W-PM", "")):
                path = bus / (name + ".jsonl")
                path.write_text(json.dumps({"clip": "train.wav", "text": text}) + "\n")
                records[name] = {
                    "status": "READY",
                    "asr_name": name,
                    "path": str(path.relative_to(repo)),
                    "transcripts_sha256": digest(path.read_bytes()),
                }
            handoff = {
                "crossfit_transcripts": records["ASR2"],
                "crossfit_transcripts_wpm": {**records["W-PM"], "status": "RUNNING"},
            }
            (bus / "B2A.json").write_text(json.dumps(handoff))
            transcripts, _ = transcripts_for(repo)
            self.assertEqual(transcripts, {"train.wav": "old noise"})
            handoff["crossfit_transcripts_wpm"]["status"] = "READY"
            (bus / "B2A.json").write_text(json.dumps(handoff))
            transcripts, provenance = transcripts_for(repo)
            self.assertEqual(transcripts, {"train.wav": ""})
            self.assertEqual(provenance["name"], "W-PM-crossfit")

    def test_crossfit_bus_reads_b_clip_schema_and_verifies_published_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            bus = repo / "outputs/handoff/v22"
            bus.mkdir(parents=True)
            path = bus / "asr-crossfit-transcripts.jsonl"
            rows = [
                {
                    "clip": "first.wav",
                    "source_id": "train_1",
                    "turn": "history",
                    "text": "history noise",
                    "fold": 0,
                },
                {
                    "clip": "last.wav",
                    "source_id": "train_1",
                    "turn": "current",
                    "text": "current noise",
                    "fold": 0,
                },
            ]
            payload = "".join(json.dumps(row) + "\n" for row in rows).encode()
            path.write_bytes(payload)
            (bus / "B2A.json").write_text(
                json.dumps(
                    {
                        "crossfit_transcripts": {
                            "status": "READY",
                            "path": str(path.relative_to(repo)),
                            "transcripts_sha256": digest(payload),
                        }
                    }
                )
            )
            transcripts, provenance = transcripts_for(repo)
            self.assertEqual(
                transcripts, {"first.wav": "history noise", "last.wav": "current noise"}
            )
            self.assertTrue(provenance["crossfit_ready"])
            self.assertEqual(
                provenance["files"], {str(path.relative_to(repo)): digest(payload)}
            )
            path.write_bytes(payload.replace(b"current noise", b"changed speech"))
            with self.assertRaisesRegex(ValueError, "published pin"):
                transcripts_for(repo)

    def test_legacy_audio_transcripts_still_merge_and_reject_conflicts(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            bus = repo / "outputs/handoff/v22"
            bus.mkdir(parents=True)
            (bus / "B2A.json").write_text("{}")
            first = (
                repo
                / "outputs/handoff/v20/asr-screen/Zipformer-30M-RNNT-6000h/segments.jsonl"
            )
            second = repo / "outputs/handoff/v20/v21-zipformer-train/transcripts.jsonl"
            for path in (first, second):
                path.parent.mkdir(parents=True)
                path.write_text(
                    json.dumps({"audio": "sample.wav", "text": "old noise"}) + "\n"
                )
            transcripts, provenance = transcripts_for(repo)
            self.assertEqual(transcripts, {"sample.wav": "old noise"})
            self.assertFalse(provenance["crossfit_ready"])
            second.write_text(
                json.dumps({"audio": "sample.wav", "text": "different noise"}) + "\n"
            )
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                transcripts_for(repo)

    def test_noise_preserves_targets_even_when_a_number_is_lost(self):
        source = {
            "id": "train_1",
            "parent_id": "train_1",
            "kind": "gold",
            "tools": [{"function": {"name": "bank.transfer"}}],
            "messages": [
                {"role": "user", "content": "previous speech"},
                {"role": "assistant", "content": "history reply"},
                {"role": "user", "content": CURRENT_PREFIX + "transfer 123"},
                {"role": "assistant", "tool_calls": [{"amount": 123}]},
                {"role": "tool", "content": "observation"},
            ],
        }
        raw = {
            "id": "train_1",
            "audio": "last.wav",
            "audio_text": "transfer 123",
            "history": [
                {"role": "user", "audio": "first.wav", "audio_text": "previous speech"}
            ],
        }
        before = copy.deepcopy(source)
        result = noisy_view(
            source, raw, {"last.wav": "garbled request", "first.wav": "noise"}, "asr"
        )
        self.assertEqual(source, before)
        self.assertEqual(result["messages"][0]["content"], "noise")
        self.assertEqual(
            result["messages"][2]["content"], CURRENT_PREFIX + "garbled request"
        )
        self.assertEqual(
            [m for m in result["messages"] if m["role"] != "user"],
            [m for m in source["messages"] if m["role"] != "user"],
        )
        self.assertIsNone(
            noisy_view(source, raw, {"last.wav": "", "first.wav": "noise"}, "asr")
        )
        with self.assertRaises(KeyError):
            noisy_view(source, raw, {"last.wav": "noise"}, "asr")

    def test_final_arms_may_use_dev_but_never_test_ancestry(self):
        rows = [{"id": "b6-train_1", "parent_id": "train_1"}]
        with self.assertRaises(ValueError):
            validate_sources(rows, ["train_1"])
        validate_sources(rows, ["train_1"], final_all_data=True)
        for row in [
            {"id": "public_test_1"},
            {"id": "copy", "ancestor_ids": ["private_test_1"]},
            {"id": "copy", "split": "public_test"},
        ]:
            with self.assertRaises(ValueError):
                validate_sources([row], [], final_all_data=True)
        validate_sources([{"id": "u2pilot-1-grocery", "runtime_panel": "public"}], [])
