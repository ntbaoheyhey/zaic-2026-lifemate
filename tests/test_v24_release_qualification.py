import contextlib
import io
import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from test_v22_release_runtime import TestEnvironment, TestHandler
from v22_release_entrypoint import prepare_session, select_rows
from v22_release_guideline import notebook
from v22_release_runtime import ReleaseWatchdog
from v24_release_qualification import execution_policy, notebook_options, panel_contract


class PublicQualificationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.data = self.root / "input"
        self.data.mkdir()
        self.layout = {"input": self.data / "public_test.jsonl", "split": "public_test"}
        self.rows = [{"id": f"fixture-{index:04d}", "audio": "audio/fixture.wav"}
                     for index in range(634)]
        self.layout["input"].write_text("".join(json.dumps(row) + "\n" for row in self.rows))
        self.release = {"qualification_panel": panel_contract(self.rows),
                        "controller": {"fewshot_token_budget": 0}, "packages": {},
                        "models": {"asr": {"kind": "whisper"}}}
        (self.root / "release.json").write_text(json.dumps(self.release))

    def select(self, **overrides):
        options = {"layout": self.layout, "root": self.data, "release": self.release,
                   "limit": None, "qualification_only": True, "qualification_shard": None}
        options.update(overrides)
        return select_rows(**options)[0]

    def test_full_panel_and_both_shards_preserve_all_ordered_rows(self):
        self.assertEqual(self.select(), self.rows)
        left = self.select(qualification_shard=0)
        right = self.select(qualification_shard=1)
        self.assertEqual((len(left), len(right)), (317, 317))
        self.assertEqual(left + right, self.rows)

    def test_partial_reordered_or_changed_panels_cannot_qualify(self):
        for rows in (self.rows[:317], list(reversed(self.rows)),
                     self.rows[:-1] + [{"id": "replacement", "audio": "audio/fixture.wav"}],
                     self.rows[:-1] + [self.rows[0]],
                     [dict(self.rows[0], audio="audio/changed.wav"), *self.rows[1:]]):
            with self.subTest(rows=len(rows)):
                self.layout["input"].write_text("".join(json.dumps(row) + "\n" for row in rows))
                with self.assertRaises(ValueError):
                    self.select(qualification_shard=0)

    def test_qualification_rejects_prefix_or_unbound_shard_or_other_split(self):
        for options in ({"limit": 317}, {"qualification_shard": 2},
                        {"qualification_shard": True},
                        {"layout": {**self.layout, "split": "private_test"}},
                        {"qualification_shard": 0, "release": {}},
                        {"qualification_shard": 0, "qualification_only": False}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.select(**options)

    def test_production_policy_is_fixed_and_p50_has_no_internal_soft_stop(self):
        self.assertEqual(execution_policy(), (30, 27))
        self.assertEqual(execution_policy(qualification_only=True), (30, 27))
        self.assertEqual(execution_policy(qualification_only=True, qualification_watchdog=50), (50, 0))
        for options in ({"qualification_watchdog": 50}, {"qualification_shard": 0},
                        {"qualification_watchdog": 31, "qualification_only": True},
                        {"qualification_only": True, "cpu_smoke": True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                execution_policy(**options)
        with self.assertRaises(ValueError):
            ReleaseWatchdog(TestHandler, {}, TestEnvironment, seconds=50)
        watchdog = ReleaseWatchdog(TestHandler, {}, TestEnvironment, seconds=50, qualification_only=True)
        self.assertEqual(watchdog.seconds, 50)

    def test_notebook_default_and_explicit_qualification_options_are_separate(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(notebook_options(), {})
        for options in ({"qualification_watchdog": 50}, {"cpu_smoke": True},
                        {"qualification_only": True, "output": "unused"}):
            with (
                patch.dict("os.environ", {"LIFEMATE_QUALIFICATION_OPTIONS_JSON": json.dumps(options)}),
                self.assertRaises(ValueError),
            ):
                notebook_options()

    def test_actual_cli_and_all_notebook_cells_execute_one_complete_shard(self):
        outputs = []
        options = {"qualification_only": True, "qualification_watchdog": 50,
                   "qualification_shard": 1}

        def local_prepare(release, data, output, **kwargs):
            output = self.root / Path(output).name
            session = prepare_session(self.root, self.data, output, **kwargs)
            self.assertEqual(session.watchdog.seconds, 50)
            self.assertEqual(session.watchdog.settings["config"]["timeout"], 50)
            self.assertEqual(session.watchdog.settings["config"]["soft_deadline_seconds"], 0)
            outputs.append(output)
            return session

        # Model and supplied kit are CPU fixtures. Selection, both entry paths,
        # watchdog IPC, actual fixture calls and the timed durable writer are real.
        runtime = types.SimpleNamespace(ToolEnv=lambda split, sid, root: TestEnvironment(sid))
        with (
            patch("v21_offline_guard.install"),
            patch("v22_release_entrypoint.verify_release", return_value=self.release),
            patch("v22_release_entrypoint.input_layout", return_value=self.layout),
            patch("v22_release_entrypoint.runtime_root", return_value=self.data),
            patch("v22_release_entrypoint.load_runtime", return_value=runtime),
            patch("v22_release_model.ReleaseSample", TestHandler),
            patch("v22_release_model.seed_everything"),
            patch.dict("os.environ", {"LIFEMATE_QUALIFICATION_OPTIONS_JSON": json.dumps(options)}),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            local_prepare(None, None, "submission.jsonl", **options).predict()
            with patch("v22_release_entrypoint.prepare_session", side_effect=local_prepare):
                namespace = {}
                for cell in notebook()["cells"]:
                    exec(compile("".join(cell["source"]), cell["id"], "exec"), namespace)  # noqa: S102
        predictions = []
        for output in outputs:
            rows = [json.loads(line) for line in output.read_text().splitlines()]
            traces = [json.loads(line) for line in output.with_suffix(".traces.jsonl").read_text().splitlines()]
            self.assertEqual(len(rows), 317)
            self.assertEqual([row["id"] for row in rows], [row["id"] for row in self.rows[317:]])
            for row, trace in zip(rows, traces, strict=True):
                self.assertEqual(set(row), {"id", "tool_calls", "state_hash", "time"})
                self.assertEqual(row.pop("time"), int(trace["elapsed_seconds"] * 1000))
                self.assertEqual(row["tool_calls"], [{"tool": "add", "arguments": {"n": 1}}])
            predictions.append(rows)
        self.assertEqual(predictions[0], predictions[1])


if __name__ == "__main__":
    unittest.main()
