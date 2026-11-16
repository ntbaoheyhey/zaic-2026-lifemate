import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v20_g1_evaluate import sha
from v21_selected import prepare, selected_jobs


class SelectedCheckpointTests(unittest.TestCase):
    def test_stopped_arm_keeps_earlier_best_and_nearby_second(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selection = root / "selection"
            selection.mkdir()
            (selection / "h20.json").write_text('{"score": 20}')
            report = {
                "arm": "C1",
                "job": "latest-stopped",
                "guard_status": "STOP",
                "quality_sha256": sha(selection / "h20.json"),
                "best_probe": {"job": "earlier-best", "score": 70},
                "second_probe": {"job": "second", "score": 67},
            }
            (selection / "report.json").write_text(json.dumps(report))
            parent = root / "parent.json"
            parent.write_text(
                json.dumps(
                    {"job": "earlier-best", "authorization": "USER-APPROVED v21"}
                )
            )
            output = root / "eval"
            output.mkdir()
            with patch("v21_selected.prepare_evaluation", return_value={}) as call:
                result = prepare(root, parent, root, selection, output, alpha=0.7)
            self.assertEqual(
                call.call_args.args[3:6], ("adapter", 0.7, "untied-merge-cache-i10")
            )
            self.assertEqual(call.call_args.kwargs["hard_wall_seconds"], 5400)
            self.assertEqual(
                call.call_args.kwargs["evaluation_bundle"],
                root / "outputs/handoff/v20/g1-evaluation-input-02",
            )
            self.assertEqual(result["required_quota_hours"], 1.5)
            self.assertEqual(selected_jobs(report), ["earlier-best", "second"])
            report["second_probe"]["score"] = 66.99
            self.assertEqual(selected_jobs(report), ["earlier-best"])
            parent.write_text(
                json.dumps(
                    {"job": "latest-stopped", "authorization": "USER-APPROVED v21"}
                )
            )
            with self.assertRaisesRegex(ValueError, "best or nearby second"):
                prepare(root, parent, root, selection, root / "invalid")
            parent.write_text(
                json.dumps(
                    {"job": "earlier-best", "authorization": "USER-APPROVED v21"}
                )
            )
            (selection / "h20.json").write_text('{"score": 80}')
            with self.assertRaises(ValueError):
                prepare(root, parent, root, selection, root / "changed")
