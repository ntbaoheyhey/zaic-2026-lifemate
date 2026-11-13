import contextlib
import io
import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from test_v22_release_runtime import TestEnvironment, TestHandler
from v22_release_entrypoint import ReleaseSession
from v22_release_guideline import notebook, write_files
from v22_release_runtime import ReleaseStore, ReleaseWatchdog

from lifemate.run_io import atomic_json


class OfficialGuidelineTests(unittest.TestCase):
    def test_notebook_run_all_uses_separate_stages_and_timed_output(self):
        events = []
        session = types.SimpleNamespace(
            load=lambda: events.append("models"),
            read_samples=lambda: events.append("inputs") or [{"id": "sample"}],
            predict=lambda **kw: events.append(("predict", kw)) or {},
        )

        def prepare(release, data, output):
            self.assertEqual(output.name, "jupyter_submission.jsonl")
            events.append("prepare")
            return session

        modules = {
            "v22_release_model": types.SimpleNamespace(
                seed_everything=lambda seed: events.append(("seed", seed))
            ),
            "v22_release_entrypoint": types.SimpleNamespace(prepare_session=prepare),
        }
        # Executing every generated cell detects ordering and import failures.
        with (
            patch.dict("sys.modules", modules),
            patch("sys.path", []),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            namespace = {}
            for cell in notebook()["cells"]:
                exec(  # noqa: S102 -- execute only our generated notebook cells
                    compile("".join(cell["source"]), cell["id"], "exec"), namespace
                )
        self.assertEqual(
            events,
            [
                ("seed", 2026),
                "prepare",
                "models",
                "inputs",
                ("predict", {"include_time": True}),
            ],
        )

    def test_cli_and_preloaded_notebook_use_same_real_worker_and_environment(self):
        results = []
        for preloaded in (False, True):
            with tempfile.TemporaryDirectory() as d:
                root = Path(d)
                worker = ReleaseWatchdog(TestHandler, {}, TestEnvironment, startup=10)
                session = ReleaseSession(
                    worker, root / "submission.jsonl", {"cpu_smoke": False}, {}
                )
                session.rows = [{"id": "sample"}]
                with contextlib.redirect_stdout(io.StringIO()):
                    if preloaded:
                        session.load()
                    report = session.predict(include_time=preloaded)
                self.assertEqual(len(report["model_load_seconds"]), 1)
                prediction = json.loads((root / "submission.jsonl").read_text())
                trace = json.loads((root / "submission.traces.jsonl").read_text())
                if preloaded:
                    self.assertEqual(
                        prediction.pop("time"), int(trace["elapsed_seconds"] * 1000)
                    )
                results.append(prediction)
        self.assertEqual(results[0], results[1])
        self.assertEqual(
            results[0]["tool_calls"], [{"tool": "add", "arguments": {"n": 1}}]
        )

    def test_timing_survives_torn_output_recovery_without_replaying_tools(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / "jupyter_submission.jsonl"
            rows = [{"id": "sample"}]
            outcome = {
                "prediction": {"id": "sample", "tool_calls": [], "state_hash": "hash"},
                "trace": {"id": "sample", "elapsed_seconds": 1.2345},
            }
            with ReleaseStore(output, {}, rows, include_time=True) as store:
                attempt = store.attempts / "000000"
                attempt.mkdir()
                atomic_json(attempt / "input.json", rows[0])
                atomic_json(attempt / "outcome.json", outcome)
                store.append(outcome)
            output.write_bytes(b'{"id":')
            with ReleaseStore(output, {}, rows, include_time=True) as store:
                self.assertEqual(store.completed, ["sample"])
            self.assertEqual(json.loads(output.read_text())["time"], 1234)
            with (
                self.assertRaisesRegex(ValueError, "changed"),
                ReleaseStore(output, {}, rows),
            ):
                pass

    def test_timed_outputs_require_real_finite_elapsed_time(self):
        for elapsed in (None, float("inf"), -1, True):
            store = ReleaseStore(
                "unused.jsonl", {}, [{"id": "sample"}], include_time=True
            )
            with (
                self.subTest(elapsed=elapsed),
                self.assertRaisesRegex(ValueError, "observed"),
            ):
                store.accept(
                    {
                        "prediction": {
                            "id": "sample",
                            "tool_calls": [],
                            "state_hash": "hash",
                        },
                        "trace": {"id": "sample", "elapsed_seconds": elapsed},
                    }
                )

    def test_official_shells_and_documentation_are_present_and_no_data_is_copied(self):
        with tempfile.TemporaryDirectory() as d:
            paths = write_files(d)
            self.assertIn("training_code/README.md", paths)
            self.assertIn("predict_notebook.ipynb", paths)
            self.assertIn('"$@"', (Path(d) / "predict.sh").read_text())
            self.assertTrue((Path(d) / "predict.sh").stat().st_mode & 0o111)
            self.assertEqual(len(paths), 5)


if __name__ == "__main__":
    unittest.main()
