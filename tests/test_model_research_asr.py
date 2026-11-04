import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import model_research_asr as research


class ResearchASRTests(unittest.TestCase):
    @staticmethod
    def summary(cer=0.20, recall=0.5):
        return {
            "samples": 152,
            "selection_sha256": "same-ordered-selection",
            "asr": {
                "surface": {"unique_audio": {"cer": cer}},
                "slots": {"name-or-other-text": {"recall_gold_present": recall}},
                "timing": {"per_sample_p95_seconds": 1},
                "missing_turns": 0,
            },
        }

    def test_b2_requires_two_percentage_points_and_strictly_better_recall(self):
        baseline = self.summary()
        for cer, recall, expected in [
            (0.18, 0.6, True),
            (0.18001, 0.6, False),
            (0.18, 0.5, False),
            (0.18, None, False),
        ]:
            with self.subTest(cer=cer, recall=recall):
                result = research.b2_comparison(
                    baseline, baseline, self.summary(cer, recall)
                )
                self.assertEqual(result["recommend_user_approval"], expected)
        candidate = self.summary(0.17, 0.6)
        candidate["asr"]["timing"]["per_sample_p95_seconds"] = 9
        result = research.b2_comparison(baseline, baseline, candidate)
        self.assertTrue(result["recommend_user_approval"])
        self.assertFalse(result["filters"]["control"]["checks"]["p95_guard"])

    def test_b2_rejects_partial_mismatched_or_missing_audio(self):
        baseline = self.summary()
        for key, value in [("samples", 2), ("selection_sha256", "different")]:
            candidate = self.summary(0.17, 0.6)
            candidate[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                research.b2_comparison(baseline, baseline, candidate)
            with self.subTest(baseline=key), self.assertRaises(ValueError):
                research.b2_comparison(baseline, candidate, baseline)
        candidate = self.summary(0.17, 0.6)
        candidate["asr"]["missing_turns"] = 1
        result = research.b2_comparison(baseline, baseline, candidate)
        self.assertFalse(result["recommend_user_approval"])

    def test_b2_shared_supervisor_rejects_reservations_pause_and_wrong_worker(self):
        state = {"running_jobs": [{"worker_pid": 123}]}
        with patch.object(research, "active", return_value=True):
            research.require_v6_model_slot(state, 123)
            for extra in [
                {"reservations": [{"id": "any-chat", "status": "active"}]},
                {"user_paused": True},
                {"p2_v5": {"user_paused": True}},
                {"running_jobs": []},
                {"running_jobs": [{"worker_pid": 456}]},
                {"running_jobs": [{"worker_pid": 123}, {"worker_pid": 456}]},
            ]:
                with self.subTest(extra=extra), self.assertRaises(ValueError):
                    research.require_v6_model_slot({**state, **extra}, 123)
        with (
            patch.object(research, "active", return_value=False),
            self.assertRaises(ValueError),
        ):
            research.require_v6_model_slot(state, 123)

    def test_b2_requires_completed_b_measurement(self):
        Path("outputs").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir="outputs") as directory:
            path = Path(directory)
            summary = self.summary()
            summary["run_json"] = str(path / "run.json")
            (path / "summary.json").write_text(json.dumps(summary))
            run = {"status": "completed", "completed_samples": 152}
            (path / "run.json").write_text(json.dumps(run))
            self.assertEqual(
                research.load_finetuned_summary(path / "summary.json", self.summary()),
                summary,
            )
            for extra in [
                {"status": "running"},
                {"completed_samples": 2},
            ]:
                (path / "run.json").write_text(json.dumps({**run, **extra}))
                with self.subTest(extra=extra), self.assertRaises(ValueError):
                    research.load_finetuned_summary(
                        path / "summary.json", self.summary()
                    )
            other = copy.deepcopy(summary)
            other["run_json"] = "../outside-run.json"
            (path / "summary.json").write_text(json.dumps(other))
            with self.assertRaises(ValueError):
                research.load_finetuned_summary(path / "summary.json", self.summary())

    def test_main_models_and_absolute_paths_are_rejected(self):
        for path in [
            "models/qwen3-asr",
            "outputs/model-research/../../models",
            str(Path.cwd()),
        ]:
            with self.assertRaises(ValueError):
                research.research_path(path)
        self.assertEqual(
            research.research_path("outputs/model-research/test"),
            Path("outputs/model-research/test"),
        )

    def test_pinned_model_does_not_accept_substituted_weights(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            repo = next(iter(research.PINS))
            manifest = {
                "repo_id": repo,
                "revision": research.PINS[repo],
                "files_sha256": {
                    "model.safetensors": "wrong",
                    "config.json": "unused",
                    "preprocessor_config.json": "unused",
                    "tokenizer_config.json": "unused",
                    "tokenizer.json": "unused",
                },
            }
            (path / "download-manifest.json").write_text(json.dumps(manifest))
            (path / "model.safetensors").write_bytes(b"changed")
            with patch.object(research, "research_path", return_value=path):
                with self.assertRaisesRegex(ValueError, "checksum"):
                    research.model_identity(path)
                manifest["revision"] = "other"
                (path / "download-manifest.json").write_text(json.dumps(manifest))
                with self.assertRaisesRegex(ValueError, "revision"):
                    research.model_identity(path)

    def test_no_context_or_gold_reaches_whisper(self):
        calls = []
        backend = research.WhisperResearchASR.__new__(research.WhisperResearchASR)
        backend.model = SimpleNamespace(
            generate=lambda *a, **kw: (
                calls.append((a, kw)) or SimpleNamespace(text=" heard ")
            )
        )
        self.assertEqual(backend.transcribe("audio.wav"), "heard")
        self.assertIsNone(calls[0][1]["initial_prompt"])
        self.assertEqual(calls[0][1]["language"], "vi")
        self.assertFalse(calls[0][1]["condition_on_previous_text"])
        with self.assertRaises(ValueError):
            backend.transcribe("audio.wav", context="forbidden")
        self.assertEqual(len(calls), 1)

    def test_reserved_or_unsupervised_work_cannot_load_model(self):
        own = {"id": "model-research-asr", "status": "active"}
        other = {"id": "other-chat", "status": "active"}
        supervisor = {"running_jobs": [{"worker_pid": 123}]}
        with patch.object(research, "active", return_value=True):
            research.require_model_slot({"reservations": [own]}, supervisor, 123)
            for state, job_state in [
                ({"reservations": [{**own, "status": "waiting"}]}, supervisor),
                ({"reservations": [own, other]}, supervisor),
                ({"reservations": [own], "user_paused": True}, supervisor),
                ({"reservations": [own], "running_jobs": [{}]}, supervisor),
                ({"reservations": [own]}, {}),
            ]:
                with self.subTest(state=state), self.assertRaises(ValueError):
                    research.require_model_slot(state, job_state, 123)


if __name__ == "__main__":
    unittest.main()
