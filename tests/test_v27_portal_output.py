"""Production output contract: input variation, isolated failures, durable fallback."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ensure_submission
from submission_entrypoint import input_layout, runtime_root
from test_v22_release_runtime import TestEnvironment
from v21_release import visible_rows
from v22_release_entrypoint import ReleaseSession
from v22_release_guideline import write_files
from v22_release_runtime import ReleaseStore, ReleaseWatchdog


class SampleFailureHandler:
    def __init__(self, settings):
        self.settings = settings

    def __call__(self, row, publish):
        env = self.sample_environment(row["id"], publish)
        env.call("add", {"n": 1})
        if row["id"].startswith("dead"):
            os._exit(7)
        if row["id"] == "decode-error":
            raise ValueError("synthetic decoding failure")
        if row["id"] == "malformed":
            return {"trace": []}
        return {"trace": {"stop_reason": "complete"}}


class StartupFailureHandler:
    def __init__(self, settings):
        raise ValueError("synthetic unavailable model")


class PortalOutputTests(unittest.TestCase):
    def fixture(self, root, split="private_test", ids=("one", "two")):
        folder = root / split
        (folder / "zaic_tools").mkdir(parents=True)
        (folder / "zaic_tools/__init__.py").write_text("# fixture")
        (folder / (split + "_tools_catalog.json")).write_text("{}")
        (folder / "audio").mkdir()
        (folder / "audio/one.wav").write_bytes(b"fixture")
        rows = [
            {"id": sid, "context": {}, "history": [], "audio": "audio/one.wav"}
            for sid in ids
        ]
        (folder / (split + ".jsonl")).write_text(
            "".join(json.dumps(r) + "\n" for r in rows)
        )
        return rows

    def test_production_whitelists_unknown_fields_and_audio_history(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            rows = self.fixture(root, ids=("mẫu có dấu.1",))
            rows[0].update(label={"not_model_visible": True}, extra="ignored")
            rows[0]["history"] = [
                {
                    "role": "user",
                    "audio": "audio/one.wav",
                    "text": "gold",
                    "audio_text": "gold",
                }
            ]
            layout = input_layout(root)
            layout["input"].write_text(json.dumps(rows[0]) + "\n")
            with self.assertRaises(ValueError):
                visible_rows(layout, root, release_input=True)
            actual = visible_rows(layout, root, release_input=True, production=True)[0]
            self.assertEqual(set(actual), {"id", "context", "history", "audio"})
            self.assertEqual(
                actual["history"], [{"role": "user", "audio": "audio/one.wav"}]
            )
            self.assertEqual(actual["id"], rows[0]["id"])

    def test_production_prioritizes_private_and_rejects_escaping_ids(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for split in ("public_test", "train", "private_test"):
                self.fixture(root, split)
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                input_layout(root)
            layout = input_layout(root, production=True)
            self.assertEqual(layout["split"], "private_test")
            self.assertEqual(runtime_root(layout, root / "work"), root.resolve())
            for sid in ("", "../bad", "bad/name", "bad\\name"):
                layout["input"].write_text(json.dumps({"id": sid}) + "\n")
                with self.assertRaisesRegex(ValueError, "safe"):
                    visible_rows(layout, root, production=True)

    def test_valid_public_rows_are_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.fixture(root, "public_test")
            layout = input_layout(root)
            self.assertEqual(
                visible_rows(layout, root, release_input=True),
                visible_rows(layout, root, release_input=True, production=True),
            )

    def test_orphan_outputs_are_preserved_for_cli_and_notebook(self):
        for filename in ("submission.jsonl", "jupyter_submission.jsonl"):
            with tempfile.TemporaryDirectory() as d:
                output = Path(d) / filename
                output.write_bytes(b"unrelated previous content")
                with (
                    self.assertRaisesRegex(ValueError, "Orphan"),
                    ReleaseStore(output, {}, []),
                ):
                    pass
                with ReleaseStore(output, {}, [], production=True):
                    pass
                backups = list(Path(d).glob(filename + ".preexisting-*"))
                self.assertEqual(len(backups), 1)
                self.assertEqual(backups[0].read_bytes(), b"unrelated previous content")
                self.assertEqual(output.read_bytes(), b"")

    def test_worker_crash_decode_and_protocol_errors_preserve_one_environment_and_continue(
        self,
    ):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            environments = []

            def environment(sid):
                env = TestEnvironment(sid)
                environments.append(env)
                return env

            worker = ReleaseWatchdog(SampleFailureHandler, {}, environment, startup=10)
            session = ReleaseSession(
                worker,
                root / "submission.jsonl",
                {"cpu_smoke": False},
                {"production": True},
            )
            session.rows = [
                {"id": sid}
                for sid in ("dead-0", "decode-error", "malformed", "healthy")
            ]
            with contextlib.redirect_stdout(io.StringIO()):
                session.predict()
            actual = [
                json.loads(line)
                for line in (root / "submission.jsonl").read_text().splitlines()
            ]
            self.assertEqual(len(environments), 4)
            self.assertEqual([r["id"] for r in actual], [r["id"] for r in session.rows])
            self.assertTrue(all(len(r["tool_calls"]) == 1 for r in actual))
            self.assertEqual(
                [r["state_hash"] for r in actual],
                [env.get_state_hash() for env in environments],
            )
            self.assertLessEqual(worker.worker_starts, 4)

    def test_startup_failure_is_bounded_and_all_samples_get_their_own_state(self):
        with tempfile.TemporaryDirectory() as d:
            worker = ReleaseWatchdog(
                StartupFailureHandler, {}, TestEnvironment, startup=10
            )
            session = ReleaseSession(
                worker,
                Path(d) / "submission.jsonl",
                {"cpu_smoke": False},
                {"production": True},
            )
            session.rows = [{"id": str(i)} for i in range(6)]
            with contextlib.redirect_stdout(io.StringIO()) as log:
                session.predict()
            actual = [
                json.loads(line) for line in session.output.read_text().splitlines()
            ]
            self.assertEqual(worker.worker_starts, 4)
            self.assertEqual(log.getvalue().count('"worker_restart"'), 3)
            self.assertEqual(len(actual), 6)
            self.assertTrue(
                all(
                    r["state_hash"] == TestEnvironment(r["id"]).get_state_hash()
                    for r in actual
                )
            )
            self.assertTrue(all(r["tool_calls"] == [] for r in actual))

    def test_environment_construction_failure_continues_without_inventing_state(self):
        with tempfile.TemporaryDirectory() as d:
            constructed = []

            def environment(sid):
                constructed.append(sid)
                if sid == "unavailable":
                    raise ValueError("synthetic environment failure")
                return TestEnvironment(sid)

            worker = ReleaseWatchdog(SampleFailureHandler, {}, environment, startup=10)
            session = ReleaseSession(
                worker,
                Path(d) / "submission.jsonl",
                {"cpu_smoke": False},
                {"production": True},
            )
            session.rows = [{"id": sid} for sid in ("unavailable", "healthy")]
            with contextlib.redirect_stdout(io.StringIO()):
                session.predict()
            rows = [
                json.loads(line) for line in session.output.read_text().splitlines()
            ]
            self.assertEqual(constructed, ["unavailable", "healthy"])
            self.assertEqual(rows[0]["state_hash"], "")
            self.assertEqual(rows[0]["tool_calls"], [])
            self.assertEqual(len(rows[1]["tool_calls"]), 1)
            traces = [
                json.loads(line)
                for line in session.output.with_suffix(".traces.jsonl")
                .read_text()
                .splitlines()
            ]
            self.assertFalse(traces[0]["state_hash_known"])
            with self.assertRaisesRegex(ValueError, "official state"):
                ReleaseStore(Path(d) / "strict.jsonl", {}, session.rows).accept(
                    {
                        "prediction": {k: v for k, v in rows[0].items() if k != "time"},
                        "trace": traces[0],
                    }
                )

    def test_final_snapshot_failure_uses_confirmed_same_environment_and_continues(self):
        class FinalSnapshotFailure(TestEnvironment):
            def get_state_hash(self):
                self.reads = getattr(self, "reads", 0) + 1
                if self.id == "snapshot-error" and self.reads >= 4:
                    raise ValueError("synthetic final snapshot failure")
                return super().get_state_hash()

        with tempfile.TemporaryDirectory() as d:
            worker = ReleaseWatchdog(
                SampleFailureHandler, {}, FinalSnapshotFailure, startup=10
            )
            session = ReleaseSession(
                worker,
                Path(d) / "submission.jsonl",
                {"cpu_smoke": False},
                {"production": True},
            )
            session.rows = [{"id": sid} for sid in ("snapshot-error", "healthy")]
            with contextlib.redirect_stdout(io.StringIO()):
                session.predict()
            rows = [
                json.loads(line) for line in session.output.read_text().splitlines()
            ]
            expected = TestEnvironment("snapshot-error")
            expected.call("add", {"n": 1})
            self.assertEqual(rows[0]["state_hash"], expected.get_state_hash())
            self.assertEqual(rows[0]["tool_calls"], expected.get_tool_calls())
            self.assertEqual(len(rows[1]["tool_calls"]), 1)

    def ensure(self, root, output):
        class ToolEnv:
            def __init__(self, split, sid, root):
                self.sid = sid

            def get_state_hash(self):
                return "untouched-" + self.sid

        import types

        with (
            patch.dict(
                sys.modules, {"zaic_tools": types.SimpleNamespace(ToolEnv=ToolEnv)}
            ),
            patch.object(
                sys, "argv", ["ensure", "--data", str(root), "--output", str(output)]
            ),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            return ensure_submission.main()

    def test_safety_net_preserves_complete_bytes_and_repairs_torn_line_and_symlink(
        self,
    ):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "data"
            self.fixture(root)
            output = Path(d) / "submission.jsonl"
            complete = "".join(
                json.dumps(
                    {
                        "id": sid,
                        "tool_calls": [],
                        "state_hash": "original-" + sid,
                        "time": 1,
                    }
                )
                + "\n"
                for sid in ("one", "two")
            ).encode()
            output.write_bytes(complete)
            self.assertEqual(self.ensure(root, output), 0)
            self.assertEqual(output.read_bytes(), complete)
            output.write_bytes(complete + b'{"id":')
            self.assertEqual(self.ensure(root, output), 0)
            self.assertEqual(output.read_bytes(), complete)
            target = Path(d) / "external"
            target.write_bytes(complete.splitlines(keepends=True)[0] + b'{"id":')
            output.unlink()
            output.symlink_to(target)
            self.assertEqual(self.ensure(root, output), 0)
            self.assertFalse(output.is_symlink())
            actual = [json.loads(line) for line in output.read_text().splitlines()]
            self.assertEqual(actual[0]["state_hash"], "original-one")
            self.assertEqual(actual[1]["state_hash"], "untouched-two")
            self.assertTrue(target.read_bytes().endswith(b'{"id":'))
            self.assertEqual(output.stat().st_mode & 0o777, 0o644)

    def test_non_file_output_is_preserved_and_replaced(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "data"
            self.fixture(root)
            output = Path(d) / "submission.jsonl"
            output.mkdir()
            (output / "keep").write_text("original")
            self.assertEqual(self.ensure(root, output), 0)
            self.assertTrue(output.is_file())
            self.assertEqual(
                len(list(Path(d).glob("submission.jsonl.not-a-file-*"))), 1
            )

    def test_predict_shell_runs_safety_net_only_without_arguments_and_logs_status(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            write_files(root)
            script = root / "predict.sh"
            # Redirect fixed container paths into the fixture without executing model code.
            script.write_text(
                script.read_text()
                .replace("/result", str(root / "result"))
                .replace("/code", str(root))
            )
            binary = root / "bin"
            binary.mkdir()
            stub = binary / "python"
            stub.write_text(
                '#!/bin/bash\ncase "$1" in *ensure_submission.py) echo safety-net; exit 0;; *) echo entrypoint-failed; exit 7;; esac\n'
            )
            stub.chmod(0o755)
            env = {**os.environ, "PATH": str(binary) + os.pathsep + os.environ["PATH"]}
            first = subprocess.run(
                ["bash", str(script)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertIn('"entrypoint_exit": 7', first.stdout)
            self.assertIn("safety-net", first.stdout)
            second = subprocess.run(
                ["bash", str(script), "--qualification-only"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(second.returncode, 7)
            self.assertNotIn("safety-net", second.stdout)


if __name__ == "__main__":
    unittest.main()
