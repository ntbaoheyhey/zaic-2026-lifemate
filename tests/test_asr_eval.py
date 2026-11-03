import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import asr_eval
import test_audio_pipeline

from lifemate.asr import MLXASR, visible_asr_context


class ASREvalTests(unittest.TestCase):
    def fixture(self):
        row = test_audio_pipeline.AudioTests().row()
        row["final_state"] = "SECRET_STATE"
        row["context"]["installed_apps"]["light"]["hidden"] = "SECRET_HIDDEN"
        catalog = {
            "light.list": {"description": "Find devices", "parameters": {}},
            "light.set": {
                "description": "Set device",
                "parameters": {
                    "properties": {"state": {"enum": ["enabled", "disabled"]}}
                },
            },
            "uninstalled.tool": {"description": "SECRET_UNINSTALLED"},
        }
        return row, catalog

    def test_context_is_whitelisted_and_does_not_use_gold_or_tool_results(self):
        row, catalog = self.fixture()
        row["history"].append(
            {
                "role": "assistant",
                "text": "SECRET_ASSISTANT",
                "tool_results": ["SECRET_RESULT"],
            }
        )
        context = visible_asr_context(row, catalog, ["recognized earlier speech"])
        self.assertIn("recognized earlier speech", context)
        self.assertIn("enabled", context)
        self.assertIn("light.list", context)
        self.assertNotIn("SECRET", context)
        self.assertNotIn("LABEL", context)

    def test_context_budget_changes_only_length_and_default_is_preserved(self):
        row, catalog = self.fixture()
        default = visible_asr_context(row, catalog, ["recognized " * 400])
        self.assertEqual(
            default, visible_asr_context(row, catalog, ["recognized " * 400], 2048)
        )
        short = visible_asr_context(row, catalog, ["recognized " * 400], 512)
        self.assertLess(len(short), len(default))
        self.assertLessEqual(len(short), 512 + len("Context:\n\nPrevious speech:\n"))
        self.assertNotIn("SECRET", short)
        with self.assertRaises(ValueError):
            visible_asr_context(row, catalog, [], 0)

    def test_history_context_uses_only_already_transcribed_utterances(self):
        row, catalog = self.fixture()
        calls = []

        class Fake:
            def transcribe(self, path, context=""):
                calls.append((path.name, context))
                return "recognized_" + path.stem

        with tempfile.TemporaryDirectory() as root:
            test_audio_pipeline.AudioTests().make_files(root)
            result = asr_eval.transcribe_sample(row, root, Fake(), catalog, "visible")
        self.assertEqual([p for p, _ in calls], ["past.wav", "final.wav"])
        self.assertNotIn("recognized_", calls[0][1])
        self.assertIn("recognized_past", calls[1][1])
        self.assertNotIn("recognized_final", calls[1][1])
        self.assertNotIn("SECRET", json.dumps(calls))
        self.assertEqual(len(result["asr_segments"]), 2)

    def test_default_mlx_request_is_unchanged_and_context_is_opt_in(self):
        requests = []
        backend = MLXASR.__new__(MLXASR)
        backend.language, backend.max_tokens = "Vietnamese", 256
        backend.model = SimpleNamespace(
            generate=lambda *args, **kwargs: (
                requests.append(kwargs) or SimpleNamespace(text="speech")
            )
        )
        backend.transcribe("test.wav")
        self.assertNotIn("system_prompt", requests[-1])
        backend.transcribe("test.wav", context="visible context")
        self.assertEqual(requests[-1]["system_prompt"], "visible context")
        self.assertEqual(requests[-1]["temperature"], 0)

    def test_resume_checks_identity_and_exact_id_prefix(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder) / "run"
            identity = {"ids": ["a", "b"], "source": "pinned"}
            meta, records = asr_eval.prepare_run(directory, identity, True)
            self.assertEqual(records, [])
            asr_eval.atomic_json(directory / "transcripts.json", [{"id": "a"}])
            self.assertEqual(len(asr_eval.prepare_run(directory, identity, True)[1]), 1)
            for changed, resume in [
                ({**identity, "source": "changed"}, True),
                (identity, False),
            ]:
                with self.assertRaises(ValueError):
                    asr_eval.prepare_run(directory, changed, resume)
            asr_eval.atomic_json(directory / "transcripts.json", [{"id": "b"}])
            with self.assertRaises(ValueError):
                asr_eval.prepare_run(directory, identity, True)
            self.assertEqual(json.loads((directory / "run.json").read_text()), meta)

    def test_asr_filter_boundaries_and_precision_exception(self):
        old = {
            "samples": 152,
            "selection_sha256": "same",
            "asr": {
                "surface": {"unique_audio": {"cer": 0.2}},
                "slots": {"name-or-other-text": {"recall_gold_present": 0.5}},
                "timing": {"per_sample_p95_seconds": 2},
                "missing_turns": {},
            },
        }
        new = copy.deepcopy(old)
        new["asr"]["surface"]["unique_audio"]["cer"] = 0.19
        new["asr"]["timing"]["per_sample_p95_seconds"] = 3
        self.assertTrue(asr_eval.asr_gate(old, new)["passed"])
        new["asr"]["timing"]["per_sample_p95_seconds"] = 3.001
        self.assertFalse(asr_eval.asr_gate(old, new)["passed"])
        self.assertTrue(asr_eval.asr_gate(old, new, True)["passed"])
        new["asr"]["slots"]["name-or-other-text"]["recall_gold_present"] = 0.49
        self.assertFalse(asr_eval.asr_gate(old, new, True)["passed"])
        new["selection_sha256"] = "different"
        with self.assertRaises(ValueError):
            asr_eval.asr_gate(old, new)
