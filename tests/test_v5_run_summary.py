import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from summarize_v5_run import load_completed, score_or_load


class CompletedRunTests(unittest.TestCase):
    def write_fixture(self, prefix):
        ids = [str(i) for i in range(152)]
        meta = {
            "status": "complete",
            "samples": 152,
            "mode": "live-audio",
            "dataset_sha256": "data",
            "selection_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
            "config": {"partition": "dev-A"},
        }
        Path(str(prefix) + ".run.json").write_text(json.dumps(meta))
        Path(str(prefix) + ".jsonl").write_text(
            "".join(json.dumps({"id": i, "tool_calls": []}) + "\n" for i in ids)
        )
        Path(str(prefix) + ".traces.jsonl").write_text(
            "".join(json.dumps({"id": i, "executed_call_count": 0}) + "\n" for i in ids)
        )
        return ids, meta

    def test_rejects_partial_wrong_mode_data_and_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            prefix = Path(folder) / "candidate"
            ids, meta = self.write_fixture(prefix)
            self.assertEqual(
                len(load_completed(prefix, ids, "live-audio", "data")[1]), 152
            )
            for key, value in [
                ("status", "running"),
                ("samples", 10),
                ("mode", "local-asr-transcripts"),
                ("dataset_sha256", "changed"),
                ("selection_sha256", "changed"),
            ]:
                Path(str(prefix) + ".run.json").write_text(
                    json.dumps({**meta, key: value})
                )
                with self.assertRaises(ValueError):
                    load_completed(prefix, ids, "live-audio", "data")

    def test_rejects_lost_actual_calls_and_trace_order(self):
        with tempfile.TemporaryDirectory() as folder:
            prefix = Path(folder) / "candidate"
            ids, _ = self.write_fixture(prefix)
            traces = [{"id": i, "executed_call_count": 0} for i in ids]
            traces[0]["executed_call_count"] = 1
            path = Path(str(prefix) + ".traces.jsonl")
            path.write_text("".join(json.dumps(t) + "\n" for t in traces))
            with self.assertRaises(ValueError):
                load_completed(prefix, ids, "live-audio", "data")
            traces[0]["executed_call_count"] = 0
            path.write_text("".join(json.dumps(t) + "\n" for t in traces[::-1]))
            with self.assertRaises(ValueError):
                load_completed(prefix, ids, "live-audio", "data")


class MetricCacheTests(unittest.TestCase):
    def test_cache_rejects_changed_prediction_without_overwriting_metrics(self):
        with tempfile.TemporaryDirectory() as folder:
            prefix = Path(folder) / "candidate"
            ids, _ = CompletedRunTests().write_fixture(prefix)
            artifact = load_completed(prefix, ids, "live-audio", "data")
            rows = [{"id": ident} for ident in ids]
            expected = {"samples": 152, "details": rows}
            with patch("summarize_v5_run.evaluate_train", return_value=expected):
                first = score_or_load(artifact, rows, {}, None, folder)
            metric_path = Path(str(prefix) + ".metrics.json")
            before = metric_path.read_bytes()
            self.assertEqual(score_or_load(artifact, rows, {}, None, folder), first)
            pred_path = Path(str(prefix) + ".jsonl")
            pred_path.write_text(pred_path.read_text() + "\n")
            with self.assertRaises(ValueError):
                score_or_load(artifact, rows, {}, None, folder)
            self.assertEqual(metric_path.read_bytes(), before)


class GoldConfirmationTests(unittest.TestCase):
    def fixture(self, folder):
        from summarize_v5_run import digest

        gold_path = Path(folder) / "gold.run.json"
        control_path = Path(folder) / "control.run.json"
        control_path.write_text("{}")
        gold = {
            "mode": "gold-transcript-train-diagnostic",
            "status": "complete",
            "dataset_sha256": "data",
            "selection_sha256": "ids",
            "manifest_sha256": "manifest",
            "source_sha256": {"agent.py": "code"},
            "config": {
                "controller": "native",
                "asr_aware_prompt": True,
                "output": "gold.jsonl",
                "asr_model": None,
            },
        }
        gold_path.write_text(json.dumps(gold))
        audio = {
            **gold,
            "mode": "live-audio",
            "config": {
                **gold["config"],
                "output": "audio.jsonl",
                "asr_model": "models/speech",
            },
        }
        summary = {
            "run_json": str(gold_path),
            "artifacts_sha256": {str(p): digest(p) for p in [gold_path, control_path]},
            "report": {"runs": [{"run": "control"}, {"run": "gold"}]},
        }
        return summary, audio, {"evidence": {"gold_run": str(control_path)}}

    def test_only_input_source_can_differ_between_gold_filter_and_audio(self):
        from summarize_v5_run import checked_gold_report

        with tempfile.TemporaryDirectory() as folder:
            summary, audio, best = self.fixture(folder)
            self.assertEqual(
                checked_gold_report(summary, audio, best), summary["report"]
            )
            audio["config"]["asr_aware_prompt"] = False
            with self.assertRaises(ValueError):
                checked_gold_report(summary, audio, best)

    def test_rejects_stale_code_ids_or_gold_control(self):
        import copy

        from summarize_v5_run import checked_gold_report

        with tempfile.TemporaryDirectory() as folder:
            summary, audio, best = self.fixture(folder)
            for key in [
                "dataset_sha256",
                "selection_sha256",
                "manifest_sha256",
                "source_sha256",
            ]:
                changed = copy.deepcopy(audio)
                changed[key] = "changed"
                with self.assertRaises(ValueError):
                    checked_gold_report(summary, changed, best)
            summary["report"]["runs"][0]["run"] = "older-best"
            with self.assertRaises(ValueError):
                checked_gold_report(summary, audio, best)
