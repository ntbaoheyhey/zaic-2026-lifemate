import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from test_baseline import CATALOG, FakeEnv, ScriptedBackend, item
from test_native_agent import NativeBackend, xml

from lifemate import baseline_agent, cli, native_agent
from lifemate.pipeline import run_sample

ASK = {
    "name": "sys.ask_missing_info",
    "arguments": {"tool_name": "light.set", "params": ["id"]},
}
WRITE = {"name": "light.set", "arguments": {"id": "l1", "power": "on"}}


def backend_for(controller, actions):
    if controller == "baseline":
        return ScriptedBackend([json.dumps(a or {"done": True}) for a in actions])
    return NativeBackend(
        [xml(a["name"], **a["arguments"]) if a else "Finished" for a in actions]
    )


class AskContinuesTests(unittest.TestCase):
    def run_policy(self, controller, actions, **kwargs):
        agent = baseline_agent if controller == "baseline" else native_agent
        backend = backend_for(controller, actions)
        env = kwargs.pop("env", FakeEnv())
        prediction, trace = agent.run_agent(item(), CATALOG, env, backend, **kwargs)
        return prediction, trace, backend

    def test_default_still_stops_at_ask_and_opt_in_does_remaining_work(self):
        for controller in ("baseline", "native"):
            with self.subTest(controller=controller):
                old, old_trace, old_backend = self.run_policy(
                    controller, [ASK, WRITE, None]
                )
                new, trace, backend = self.run_policy(
                    controller, [ASK, WRITE, None], ask_continues=True
                )
                self.assertEqual(old["tool_calls"], [ASK])
                self.assertEqual(old_trace["stop_reason"], "ask_missing_info")
                self.assertEqual(new["tool_calls"], [ASK, WRITE])
                self.assertEqual(new["state_hash"], "on")
                self.assertEqual(old_backend.messages[0], backend.messages[0])
                self.assertTrue(trace["trace"][0]["ask_continued"])
                self.assertEqual(len(backend.messages), 3)
                self.assertIn(
                    baseline_agent.SYSTEM_ASK_CONTINUES,
                    backend.messages[1][-1]["content"],
                )

    def test_repeat_guard_uses_tool_name_even_if_params_change(self):
        repeated = copy.deepcopy(ASK)
        repeated["arguments"]["params"] = ["power"]
        other = copy.deepcopy(ASK)
        other["arguments"]["tool_name"] = "light.list"
        for controller in ("baseline", "native"):
            with self.subTest(controller=controller):
                pred, trace, backend = self.run_policy(
                    controller, [ASK, repeated, other, None], ask_continues=True
                )
                self.assertEqual(pred["tool_calls"], [ASK, other])
                self.assertIn("Already asked", trace["trace"][1]["validation_error"])
                self.assertNotIn("executed", trace["trace"][1])
                if controller == "native":
                    feedback = backend.messages[2][-1]
                    self.assertEqual(feedback["role"], "tool")
                    self.assertTrue(json.loads(feedback["content"])["not_executed"])

    def test_invalid_ask_does_not_consume_guard_and_history_does_not_replay(self):
        class RejectFirst(FakeEnv):
            def __init__(self):
                super().__init__()
                self.attempts = 0

            def validate(self, name, args):
                self.attempts += 1
                if self.attempts == 1:
                    return {"ok": False, "error": "Synthetic schema rejection"}
                return super().validate(name, args)

        for controller in ("baseline", "native"):
            with self.subTest(controller=controller):
                pred, trace, _ = self.run_policy(
                    controller,
                    [ASK, ASK, None],
                    env=RejectFirst(),
                    ask_continues=True,
                )
                self.assertEqual(pred["tool_calls"], [ASK])
                self.assertIn("validation_error", trace["trace"][0])
                sample = item()
                sample["history"] = [
                    {
                        "role": "assistant",
                        "text": "Historical question",
                        "tool_calls": [ASK],
                        "tool_results": [{"ok": True}],
                    }
                ]
                module = baseline_agent if controller == "baseline" else native_agent
                pred, _ = module.run_agent(
                    sample,
                    CATALOG,
                    FakeEnv(),
                    backend_for(controller, [ASK, None]),
                    ask_continues=True,
                )
                self.assertEqual(pred["tool_calls"], [ASK])

    def test_continuation_does_not_extend_turn_budget(self):
        for controller in ("baseline", "native"):
            with self.subTest(controller=controller):
                pred, trace, backend = self.run_policy(
                    controller, [ASK, WRITE], ask_continues=True, max_steps=1
                )
                self.assertEqual(pred["tool_calls"], [ASK])
                self.assertEqual(len(backend.messages), 1)
                self.assertEqual(trace["stop_reason"], "max_steps")

    def test_late_action_after_ask_is_not_executed(self):
        for controller in ("baseline", "native"):
            with self.subTest(controller=controller):
                module = baseline_agent if controller == "baseline" else native_agent
                backend = backend_for(controller, [ASK, WRITE])
                clock = [0.0]
                complete = backend.complete
                calls = [0]

                def late(*args, calls=calls, complete=complete, clock=clock, **kwargs):
                    calls[0] += 1
                    result = complete(*args, **kwargs)
                    if calls[0] == 2:
                        clock[0] = 31.0
                    return result

                with patch.object(
                    module.time, "monotonic", side_effect=lambda clock=clock: clock[0]
                ):
                    backend.complete = late
                    pred, trace = module.run_agent(
                        item(), CATALOG, FakeEnv(), backend, ask_continues=True
                    )
                self.assertEqual(pred["tool_calls"], [ASK])
                self.assertTrue(trace["timed_out"])

    def test_native_ask_is_observation_barrier_and_pending_write_is_not_logged(self):
        backend = NativeBackend(
            [
                xml(ASK["name"], **ASK["arguments"])
                + "\n"
                + xml(WRITE["name"], **WRITE["arguments"]),
                "Finished",
            ]
        )
        pred, trace = native_agent.run_agent(
            item(), CATALOG, FakeEnv(), backend, ask_continues=True
        )
        self.assertEqual(pred["tool_calls"], [ASK])
        self.assertEqual(trace["trace"][0]["deferred_proposals"], 1)
        assistant = next(m for m in backend.messages[1] if m.get("tool_calls"))
        self.assertEqual(len(assistant["tool_calls"]), 1)
        self.assertEqual(assistant["tool_calls"][0]["function"], ASK)

    def test_pipeline_wires_flag_to_existing_environment(self):
        row = {
            "id": "synthetic",
            "audio_text": "Synthetic request",
            "audio": "a.wav",
            "context": item()["context"],
            "history": [],
            "label": {"secret": "NEVER_VISIBLE"},
        }
        for controller in ("baseline", "native"):
            backend = backend_for(controller, [ASK, WRITE, None])
            env = FakeEnv()
            pred, trace, _ = run_sample(
                row,
                "train",
                ".",
                CATALOG,
                env,
                backend,
                controller=controller,
                ask_continues=True,
            )
            self.assertEqual(pred["tool_calls"], env.get_tool_calls())
            self.assertEqual(pred["tool_calls"], [ASK, WRITE])
            self.assertFalse(trace["execution_error"])
            self.assertNotIn("NEVER_VISIBLE", json.dumps(backend.messages))
        with self.assertRaisesRegex(ValueError, "supports"):
            run_sample(
                row,
                "train",
                ".",
                CATALOG,
                FakeEnv(),
                ScriptedBackend([]),
                controller="batch-turns",
                ask_continues=True,
            )

    def test_cli_rejects_unsupported_controller_before_dataset_or_model_access(self):
        args = [
            "lifemate",
            "infer",
            "--root",
            "/absent",
            "--model",
            "/absent",
            "--output",
            "/absent/output",
            "--controller",
            "batch-turns",
            "--ask-continues",
        ]
        with (
            patch("sys.argv", args),
            patch("sys.stderr", new_callable=io.StringIO) as stderr,
            self.assertRaises(SystemExit) as caught,
        ):
            cli.main()
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("supports baseline and native", stderr.getvalue())

    def test_run_metadata_records_flag_and_resume_rejects_policy_change(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "train").mkdir()
            (root / "train/train.jsonl").write_text("synthetic")
            output = root / "result.jsonl"
            args = SimpleNamespace(
                output=str(output),
                resume=False,
                model="fake",
                backend="mlx",
                context_limit=16384,
                manifest=None,
                transcripts=None,
                controller="baseline",
                timeout=30,
                max_steps=10,
                max_tokens=256,
                split="train",
                ask_continues=True,
            )
            runtime = SimpleNamespace(ToolEnv=lambda *a, **kw: FakeEnv())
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
                ) as sample,
                patch("builtins.print"),
            ):
                cli.run_inference(
                    args, [{"id": "a"}], root, "train", {}, {}, None, None
                )
                self.assertTrue(sample.call_args.kwargs["ask_continues"])
                metadata = json.loads(output.with_suffix(".run.json").read_text())
                self.assertTrue(metadata["config"]["ask_continues"])
                args.resume, args.ask_continues = True, False
                with self.assertRaisesRegex(ValueError, "mismatch"):
                    cli.run_inference(
                        args, [{"id": "a"}], root, "train", {}, {}, None, None
                    )


if __name__ == "__main__":
    unittest.main()
