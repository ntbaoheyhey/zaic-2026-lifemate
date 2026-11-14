import json
import re
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from v25_collect import LIGHT_PATTERN, collect, light_output


class CollectionTests(unittest.TestCase):
    def test_all_lane_evidence_but_no_weights_or_attempt_payloads(self):
        for name in (
            "kp1-on.jsonl",
            "kp1-off.traces.jsonl",
            "predictions/on/A152.run.json",
            "predictions/off/SYNTH_HOLD.log",
            "fit/checkpoints/c00002880/resume-receipt.json",
            "fit/predictions/c00002880/on/A152.traces.jsonl",
            "fit/predictions/c00002880/off/H20.result.json",
            "fit/training-from-0.jsonl",
            "r-p3/rollout-2.traces.jsonl",
            "r-p0/coverage.json",
            "probe-start.json",
            "p0/public.jsonl",
            "p1/public.traces.jsonl",
            "p0/public.run.json",
            "p1/public.log",
            "training.log",
            "evaluation-on.log",
            "parent-off-audio.log",
            "parent-off-gold.log",
        ):
            self.assertIsNotNone(re.fullmatch(LIGHT_PATTERN, name), name)
        for name in (
            "fit/checkpoints/c00002880/optimizer.pt",
            "fit/checkpoints/c00002880/adapter/adapter_model.safetensors",
            "v22-plan.json",
            "r-p0/attempts/000000-0/input.json",
            "../kp1-on.jsonl",
            "other/kp1-on.jsonl",
            "model/config.json",
            "p0/public.watchdog/sample/input.json",
            "p2/public.jsonl",
        ):
            self.assertIsNone(re.fullmatch(LIGHT_PATTERN, name), name)

    def test_follows_pages_rejects_escape_and_loop(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            api = Mock()
            api.kernels_output.side_effect = [
                ([str(root / "kp1-on.jsonl")], "next"),
                ([str(root / "kp1-off.jsonl")], None),
            ]
            self.assertEqual(len(light_output(api, "owner/kernel/1", root)), 2)
            self.assertEqual(api.kernels_output.call_args.kwargs["page_token"], "next")
            api.kernels_output.side_effect = [([], "same"), ([], "same")]
            with self.assertRaisesRegex(ValueError, "repeated"):
                light_output(api, "owner/kernel/1", root)
            api.kernels_output.side_effect = [([str(root / "../kp1-on.jsonl")], None)]
            with self.assertRaisesRegex(ValueError, "escaped"):
                light_output(api, "owner/kernel/1", root)

    def test_accepts_only_the_sdk_appended_log_for_the_exact_notebook(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            api = Mock()
            api.kernels_output.return_value = ([str(root / "kernel.log")], None)
            self.assertEqual(
                light_output(api, "owner/kernel/1", root),
                [(root / "kernel.log").resolve()],
            )
            for name in ("other.log", "nested/kernel.log", "../kernel.log"):
                api.kernels_output.return_value = ([str(root / name)], None)
                with self.assertRaisesRegex(ValueError, "escaped"):
                    light_output(api, "owner/kernel/1", root)

    def fixture(self, root, *, shared=False):
        claims = root / "outputs/handoff/kaggle-claims.json"
        claims.parent.mkdir(parents=True)
        own = {
            "job": "v25d-fixture",
            "session": "V25D",
            "account": "fixture",
            "status": "running",
            "kernel_slug": "owner/fixture",
            "notebook_version": 1,
            "gpu_hours_estimate": 2,
            "quota_at_claim": 10,
            "quota_shared": shared,
        }
        other = {"session": "V24A", "job": "other", "status": "running"}
        claims.write_text(json.dumps({"schema_version": 1, "claims": [own, other]}))
        api = Mock()
        api.kernels_status.return_value.status = "RUNNING"
        api.quota_view.return_value.gpu_quota = SimpleNamespace(
            total_time_allowed=timedelta(hours=10),
            time_used=timedelta(hours=1),
            time_reserved=timedelta(0),
        )
        return claims, api, other

    def test_poll_preserves_other_lanes_and_reserves_from_first_running(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            claims, api, other = self.fixture(root)
            stamp = datetime(2026, 11, 14, 10, tzinfo=timezone.utc)
            result = collect(root, "v25d-fixture", api=api, at=stamp)
            self.assertEqual(result["remote_status"], "RUNNING")
            saved = json.loads(claims.read_text())["claims"]
            self.assertEqual(saved[1], other)
            self.assertEqual(saved[0]["first_running_observed_at"], stamp.isoformat())
            self.assertEqual(
                saved[0]["expected_end"], (stamp + timedelta(hours=2)).isoformat()
            )
            api.kernels_output.assert_not_called()
            with self.assertRaisesRegex(ValueError, "owned"):
                collect(root, "other", api=api)

    def test_terminal_collection_is_pinned_idempotent_and_shared_quota_unknown(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            claims, api, _ = self.fixture(root, shared=True)
            api.kernels_status.return_value.status = "COMPLETE"
            target = root / "outputs/kaggle/v25d-fixture/collected/kp1-on.jsonl"
            notebook_log = target.with_name("fixture.log")

            def download(*args, **kwargs):
                target.write_text("{}\n")
                notebook_log.write_text("Notebook completed\n")
                return [str(target), str(notebook_log)], None

            api.kernels_output.side_effect = download
            result = collect(root, "v25d-fixture", api=api)
            self.assertIsNone(result["gpu_hours_actual"])
            self.assertFalse(result["scored"])
            self.assertFalse(result["weights_downloaded"])
            self.assertEqual(
                set(result["files_sha256"]), {"kp1-on.jsonl", "fixture.log"}
            )
            self.assertEqual(
                json.loads(claims.read_text())["claims"][0]["status"], "done"
            )
            self.assertEqual(collect(root, "v25d-fixture", api=api), result)
            self.assertEqual(api.kernels_status.call_count, 1)
            interrupted = json.loads(claims.read_text())
            interrupted["claims"][0]["status"] = "running"
            claims.write_text(json.dumps(interrupted))
            self.assertEqual(collect(root, "v25d-fixture", api=api), result)
            self.assertEqual(
                json.loads(claims.read_text())["claims"][0]["status"], "done"
            )
            target.write_text("changed")
            with self.assertRaisesRegex(ValueError, "evidence changed"):
                collect(root, "v25d-fixture", api=api)

    def test_terminal_collection_supports_shared_output_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            shared, worktree = base / "shared", base / "worktree"
            shared.mkdir()
            worktree.mkdir()
            _, api, _ = self.fixture(shared)
            (worktree / "outputs").symlink_to(
                shared / "outputs", target_is_directory=True
            )
            api.kernels_status.return_value.status = "COMPLETE"

            def download(kernel, destination, **kwargs):
                target = Path(destination) / "kp1-on.jsonl"
                target.write_text("{}\n")
                return [str(target.resolve())], None

            api.kernels_output.side_effect = download
            result = collect(worktree, "v25d-fixture", api=api)
            self.assertEqual(set(result["files_sha256"]), {"kp1-on.jsonl"})
            self.assertEqual(collect(worktree, "v25d-fixture", api=api), result)


if __name__ == "__main__":
    unittest.main()
