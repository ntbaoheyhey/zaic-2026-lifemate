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
