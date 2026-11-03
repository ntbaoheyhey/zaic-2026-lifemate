import unittest
from unittest.mock import patch

import test_gates_v4
from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate import cli
from lifemate.native_agent import SYSTEM_CURRENT_READ, build_messages, run_agent
from lifemate.pipeline import run_sample


class CurrentReadPromptTests(unittest.TestCase):
    def test_default_preserves_input_and_only_enabled_system_changes(self):
        original = build_messages(item())
        self.assertEqual(original, build_messages(item(), current_read_prompt=False))
        enabled = build_messages(item(), current_read_prompt=True)
        self.assertEqual(original[1:], enabled[1:])
        self.assertIn(SYSTEM_CURRENT_READ, enabled[0]["content"])
        self.assertNotIn(SYSTEM_CURRENT_READ, original[0]["content"])

    def test_does_not_force_calls_or_retry_a_final_response(self):
        backend = NativeBackend(["Done"])
        prediction, trace = run_agent(
            item(), CATALOG, FakeEnv(), backend, current_read_prompt=True
        )
        self.assertEqual(prediction["tool_calls"], [])
        self.assertEqual(trace["stop_reason"], "final_text")
        self.assertEqual(len(backend.messages), 1)

    def test_pipeline_forwards_flag_and_preserves_actual_read_calls(self):
        backend = NativeBackend([xml("light.list"), "Done"])
        env = FakeEnv()
        with patch("lifemate.pipeline.make_input", return_value=item()):
            prediction, trace, _ = run_sample(
                {"id": "synthetic"},
                "train",
                ".",
                CATALOG,
                env,
                backend,
                controller="native",
                current_read_prompt=True,
            )
        self.assertIn(SYSTEM_CURRENT_READ, backend.messages[0][0]["content"])
        self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertEqual(trace["executed_call_count"], 1)
        self.assertEqual(trace["stop_reason"], "final_text")

    def test_cli_defaults_off_and_rejects_unsupported_controller(self):
        parse = test_gates_v4.V4CliTests().parse_infer
        self.assertFalse(parse([]).current_read_prompt)
        self.assertTrue(parse(["--current-read-prompt"]).current_read_prompt)
        unsupported = parse(["--current-read-prompt", "--controller", "baseline"])
        with (
            patch("argparse.ArgumentParser.parse_args", return_value=unsupported),
            self.assertRaises(SystemExit),
        ):
            cli.main()
        with self.assertRaisesRegex(ValueError, "current-read-prompt"):
            run_sample(
                {}, "train", ".", CATALOG, FakeEnv(), None, current_read_prompt=True
            )
