import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from test_ask_continues import WRITE, backend_for
from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend

from lifemate import baseline_agent, cli, native_agent
from lifemate.pipeline import run_sample


class RecheckEmptyDoneTests(unittest.TestCase):
    def test_one_reminder_can_recover_action_and_default_stays_unchanged(self):
        for controller in ("baseline", "native"):
            with self.subTest(controller=controller):
                module = baseline_agent if controller == "baseline" else native_agent
                old_backend = backend_for(controller, [None, WRITE, None])
                old, _ = module.run_agent(item(), CATALOG, FakeEnv(), old_backend)
                backend = backend_for(controller, [None, WRITE, None])
                new, trace = module.run_agent(
                    item(), CATALOG, FakeEnv(), backend, recheck_empty_done=True
                )
                self.assertEqual(old["tool_calls"], [])
                self.assertEqual(len(old_backend.messages), 1)
                self.assertEqual(new["tool_calls"], [WRITE])
                self.assertEqual(old_backend.messages[0], backend.messages[0])
                self.assertEqual(
                    backend.messages[1][-1]["content"],
                    baseline_agent.SYSTEM_RECHECK_EMPTY_DONE,
                )
                self.assertEqual(
                    sum(bool(e.get("empty_done_rechecked")) for e in trace["trace"]), 1
                )

    def test_two_empty_completions_stop_without_forcing_a_tool(self):
        for controller in ("baseline", "native"):
            module = baseline_agent if controller == "baseline" else native_agent
            backend = backend_for(controller, [None, None])
            pred, trace = module.run_agent(
                item(), CATALOG, FakeEnv(), backend, recheck_empty_done=True
            )
            self.assertEqual(pred["tool_calls"], [])
            self.assertEqual(len(backend.messages), 2)
            self.assertIn(trace["stop_reason"], {"done", "final_text"})

    def test_completion_after_a_call_is_not_rechecked(self):
        for controller in ("baseline", "native"):
            module = baseline_agent if controller == "baseline" else native_agent
            backend = backend_for(controller, [WRITE, None])
            pred, trace = module.run_agent(
                item(), CATALOG, FakeEnv(), backend, recheck_empty_done=True
            )
            self.assertEqual(pred["tool_calls"], [WRITE])
            self.assertEqual(len(backend.messages), 2)
            self.assertFalse(any(e.get("empty_done_rechecked") for e in trace["trace"]))

    def test_schema_error_then_completion_is_not_turn_zero(self):
        unavailable = {"name": "unknown.action", "arguments": {}}
        for controller in ("baseline", "native"):
            module = baseline_agent if controller == "baseline" else native_agent
            backend = backend_for(controller, [unavailable, None])
            pred, trace = module.run_agent(
                item(), CATALOG, FakeEnv(), backend, recheck_empty_done=True
            )
            self.assertEqual(pred["tool_calls"], [])
            self.assertEqual(len(backend.messages), 2)
            self.assertFalse(any(e.get("empty_done_rechecked") for e in trace["trace"]))

    def test_native_truncation_remains_repair_not_completion(self):
        class Truncated(NativeBackend):
            def complete(self, *args, **kwargs):
                result = super().complete(*args, **kwargs)
                self.last_finish_reason = (
                    "length" if len(self.messages) == 1 else "stop"
                )
                return result

        backend = Truncated(["Partial sentence", "Finished"])
        pred, trace = native_agent.run_agent(
            item(), CATALOG, FakeEnv(), backend, recheck_empty_done=True
        )
        self.assertEqual(pred["tool_calls"], [])
        self.assertIn("validation_error", trace["trace"][0])
        self.assertFalse(any(e.get("empty_done_rechecked") for e in trace["trace"]))

    def test_reminder_does_not_extend_model_turn_or_deadline_budget(self):
        for controller in ("baseline", "native"):
            with self.subTest(controller=controller):
                module = baseline_agent if controller == "baseline" else native_agent
                backend = backend_for(controller, [None, WRITE])
                pred, trace = module.run_agent(
                    item(),
                    CATALOG,
                    FakeEnv(),
                    backend,
                    recheck_empty_done=True,
                    max_steps=1,
                )
                self.assertEqual(pred["tool_calls"], [])
                self.assertEqual(trace["stop_reason"], "max_steps")
                backend = backend_for(controller, [None, WRITE])
                complete, clock, count = backend.complete, [0.0], [0]

                def late(*args, complete=complete, clock=clock, count=count, **kwargs):
                    result = complete(*args, **kwargs)
                    count[0] += 1
                    if count[0] == 2:
                        clock[0] = 31.0
                    return result

                backend.complete = late
                with patch.object(
                    module.time, "monotonic", side_effect=lambda clock=clock: clock[0]
                ):
                    pred, trace = module.run_agent(
                        item(), CATALOG, FakeEnv(), backend, recheck_empty_done=True
                    )
                self.assertEqual(pred["tool_calls"], [])
                self.assertTrue(trace["timed_out"])

    def test_pipeline_routes_recheck_independently_of_ask_continues(self):
        row = {
            "id": "synthetic",
            "audio": "a.wav",
            "audio_text": "Synthetic request",
            "context": item()["context"],
            "history": [],
            "label": {"secret": "GOLD_NOT_INPUT"},
        }
        for controller in ("baseline", "native"):
            backend = backend_for(controller, [None, WRITE, None])
            env = FakeEnv()
            pred, trace, _ = run_sample(
                row,
                "train",
                ".",
                CATALOG,
                env,
                backend,
                controller=controller,
                recheck_empty_done=True,
            )
            self.assertEqual(pred["tool_calls"], [WRITE])
            self.assertEqual(pred["tool_calls"], env.get_tool_calls())
            self.assertFalse(trace["execution_error"])
            self.assertNotIn("GOLD_NOT_INPUT", json.dumps(backend.messages))
        with self.assertRaisesRegex(ValueError, "supports"):
            run_sample(
                row,
                "train",
                ".",
                CATALOG,
                FakeEnv(),
                backend_for("baseline", []),
                controller="batch-turns",
                recheck_empty_done=True,
            )

    def test_cli_flag_is_rejected_for_unsupported_controller_before_data_access(self):
        args = [
            "lifemate",
            "infer",
            "--root",
            "/absent",
            "--model",
            "/absent",
            "--output",
            "/absent/out",
            "--controller",
            "batch-reference",
            "--recheck-empty-done",
        ]
        with (
            patch("sys.argv", args),
            patch("sys.stderr", new_callable=io.StringIO) as stderr,
            self.assertRaises(SystemExit) as caught,
        ):
            cli.main()
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("recheck-empty-done supports", stderr.getvalue())

    def test_cli_records_policy_in_provenance_and_rejects_changed_resume(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "train").mkdir()
            (root / "train/train.jsonl").write_text("synthetic")
            output = root / "out.jsonl"
            args = SimpleNamespace(
                output=str(output),
                resume=False,
                model="fake",
                backend="mlx",
                context_limit=16384,
                manifest=None,
                transcripts=None,
                split="train",
                controller="baseline",
                timeout=30,
                max_steps=10,
                max_tokens=256,
                ask_continues=False,
                recheck_empty_done=True,
            )
            runtime = SimpleNamespace(ToolEnv=lambda *a, **k: FakeEnv())
            sample_result = (
                {"tool_calls": [], "state_hash": "off"},
                {"elapsed_seconds": 0.1, "stop_reason": "done"},
                None,
            )
            with (
                patch("lifemate.backends.load_backend"),
                patch("lifemate.cli.load_runtime", return_value=runtime),
                patch(
                    "lifemate.pipeline.run_sample", return_value=sample_result
                ) as run,
                patch("builtins.print"),
            ):
                cli.run_inference(
                    args, [{"id": "t"}], root, "train", {}, {}, None, None
                )
                self.assertTrue(run.call_args.kwargs["recheck_empty_done"])
                self.assertFalse(run.call_args.kwargs["ask_continues"])
                self.assertTrue(
                    json.loads(output.with_suffix(".run.json").read_text())["config"][
                        "recheck_empty_done"
                    ]
                )
                args.resume, args.recheck_empty_done = True, False
                with self.assertRaisesRegex(ValueError, "mismatch"):
                    cli.run_inference(
                        args, [{"id": "t"}], root, "train", {}, {}, None, None
                    )


if __name__ == "__main__":
    unittest.main()
