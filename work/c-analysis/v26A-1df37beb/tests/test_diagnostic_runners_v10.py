"""Exercise diagnostic entry points at the pipeline's three-result boundary."""

import json
import os
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import diagnostic_empty_recheck_v10 as empty
import diagnostic_oracles_v10 as oracle


class DiagnosticRunnerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.cwd = Path.cwd()
        os.chdir(self.directory.name)
        lock = Path("outputs/handoff/mac-model.lockdir")
        lock.mkdir(parents=True)
        Path("outputs/handoff/mac-model.json").write_text('{"session":"D"}')

    def tearDown(self):
        os.chdir(self.cwd)
        self.directory.cleanup()

    def dependencies(self, stack, module, rows):
        stack.enter_context(patch.object(module, "selected", return_value=rows))
        stack.enter_context(patch.object(module, "tools_from_catalog", return_value={}))
        stack.enter_context(
            patch.object(
                module,
                "load_runtime",
                return_value=SimpleNamespace(ToolEnv=lambda *a, **kw: object()),
            )
        )
        stack.enter_context(patch.object(module, "MLXBackend", return_value=object()))
        stack.enter_context(patch.object(module, "FewShotBank", return_value=object()))

    def test_oracle_entrypoint_preserves_pipeline_prediction_and_trace(self):
        rows = [{"id": "one", "label": {"tool_calls": [{"name": "x"}]}}]
        prediction = {"tool_calls": [], "state_hash": "state"}
        trace = {"trace": [], "stop_reason": "final_text"}
        with ExitStack() as stack:
            self.dependencies(stack, oracle, rows)
            stack.enter_context(
                patch.object(
                    oracle, "run_sample", return_value=(prediction, trace, None)
                )
            )
            stack.enter_context(
                patch.object(
                    sys,
                    "argv",
                    [
                        "oracle",
                        "--root",
                        ".",
                        "--model",
                        "unused",
                        "--mode",
                        "sequence",
                        "--output",
                        "oracle.jsonl",
                    ],
                )
            )
            oracle.main()
        result = json.loads(Path("oracle.jsonl").read_text())
        self.assertEqual(result, {"id": "one", **prediction})
        recorded = json.loads(Path("oracle.traces.jsonl").read_text())
        self.assertEqual(recorded["oracle_name_sequence"], ["x"])
        self.assertEqual(
            json.loads(Path("oracle.run.json").read_text())["status"], "complete"
        )

    def test_empty_runner_checks_control_and_keeps_treatment(self):
        control = {"id": "one", "tool_calls": [], "state_hash": "initial"}
        trace = {
            "id": "one",
            "trace": [{"step": 0, "model_output": "", "final_text": True}],
            "stop_reason": "final_text",
        }
        config = {
            "backend": "mlx",
            "model": "unused",
            "fewshot_bank": "unused",
            "controller": "native",
            "timeout": 60,
            "max_steps": 10,
            "max_tokens": 256,
            "block_repeated_calls": True,
            "min_generation_seconds": 3,
            "fewshot_token_budget": 2048,
        }
        Path("control.jsonl").write_text(json.dumps(control) + "\n")
        Path("control.traces.jsonl").write_text(json.dumps(trace) + "\n")
        Path("control.run.json").write_text(json.dumps({"config": config}))
        treatment = {
            "tool_calls": [{"name": "x", "arguments": {}}],
            "state_hash": "changed",
        }
        with ExitStack() as stack:
            self.dependencies(stack, empty, [{"id": "one"}])
            runner = stack.enter_context(
                patch.object(
                    empty,
                    "run_sample",
                    side_effect=[
                        (
                            {k: v for k, v in control.items() if k != "id"},
                            trace.copy(),
                            None,
                        ),
                        (treatment, trace.copy(), None),
                    ],
                )
            )
            stack.enter_context(
                patch.object(
                    sys,
                    "argv",
                    [
                        "empty",
                        "--root",
                        ".",
                        "--control",
                        "control.jsonl",
                        "--output",
                        "treatment.jsonl",
                    ],
                )
            )
            empty.main()
        self.assertEqual(runner.call_count, 2)
        self.assertFalse(
            runner.call_args_list[0].kwargs.get("recheck_empty_done", False)
        )
        self.assertTrue(runner.call_args_list[1].kwargs["recheck_empty_done"])
        result = json.loads(Path("treatment.jsonl").read_text())
        self.assertEqual(result["state_hash"], "changed")
        report = json.loads(Path("treatment.run.json").read_text())
        self.assertEqual(report["status"], "complete")
        self.assertEqual(report["controls_verified"], ["one"])
        self.assertEqual(report["reused"], [])


if __name__ == "__main__":
    unittest.main()
