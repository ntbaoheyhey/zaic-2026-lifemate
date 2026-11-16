import base64
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v20_score_g0 import collect_panel, fit_verdict, score, teacher_metric


class V20ScoreTests(unittest.TestCase):
    def test_r2_retry_uses_r2_panels_and_preserves_missing_outputs(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            job = "v20-g0-r-02"
            plan = {
                "r2_spec": {"evaluation_policy": "v20-g0-r"},
                "file_pins": {},
                "gold_files": {
                    "config.json": base64.b64encode(
                        json.dumps({"panels": {"h50": ["h-source"]}}).encode()
                    ).decode()
                },
            }
            path = repo / "kaggle/jobs" / job / "plan.local.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(plan))
            collected = repo / "collected"
            collected.mkdir()
            (collected / "input-provenance.json").write_text(
                json.dumps(
                    {
                        "job": job,
                        "plan_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                        "source_sha256": {},
                    }
                )
            )
            (repo / "outputs").mkdir()
            (repo / "outputs/dev-ab.json").write_text(
                json.dumps({"partitions": {"dev-A": ["a-source"]}})
            )
            with (
                patch("v20_score_g0.read_jsonl", return_value=[]),
                patch("v20_score_g0.load_runtime"),
                patch("v20_score_g0.tools_from_catalog", return_value={}),
            ):
                result = score(job, collected, repo, repo / "verdict", repo)
            self.assertEqual(result["status"], "INCOMPLETE")
            self.assertEqual(
                set(result["panels"]),
                {"a100-a152", "a100-h50", "a035-a152", "a035-h50"},
            )
            self.assertFalse(result["promotion"])

    def test_failed_teacher_forward_stays_in_denominator(self):
        panel = {
            "complete": True,
            "traces": {
                "a": {
                    "teacher_forced": [
                        {"message_index": 2, "current": True, "exact_action": True}
                    ]
                },
                "b": {"timed_out": True},
            },
        }
        result = teacher_metric(panel, {"a": {2: True}, "b": {2: True}})
        self.assertEqual(result["exact_action_percent"], 50)
        self.assertEqual(result["targets"], 2)

    def test_partial_cannot_pass_and_fixed_boundary_is_inclusive(self):
        teacher = {"complete_sources": True, "exact_action_percent": 95}
        self.assertEqual(fit_verdict(teacher, {"complete": False}), "INCOMPLETE")
        self.assertEqual(fit_verdict(teacher, {"complete": True, "score": 85}), "PASS")
        self.assertEqual(
            fit_verdict(teacher, {"complete": True, "score": 84.9}), "FAIL"
        )

    def test_duplicate_shard_rows_rejected_and_missing_trace_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "predictions.jsonl"
            row = json.dumps({"id": "a"}) + "\n"
            p.write_text(row)
            result = collect_panel([p], ["a"])
            self.assertFalse(result["complete"])
            self.assertEqual(result["missing_trace_ids"], ["a"])
            p.write_text(row * 2)
            with self.assertRaises(ValueError):
                collect_panel([p], ["a"])


if __name__ == "__main__":
    unittest.main()
