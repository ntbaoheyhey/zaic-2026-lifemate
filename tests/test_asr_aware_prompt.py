import unittest

import test_gates_v4
from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend

from lifemate.native_agent import SYSTEM_ASR_AWARE, build_messages, run_agent


class ASRAwarePromptTests(unittest.TestCase):
    def test_flag_only_adds_generic_system_guidance(self):
        original = build_messages(item())
        self.assertEqual(original, build_messages(item(), asr_aware_prompt=False))
        aware = build_messages(item(), asr_aware_prompt=True)
        self.assertEqual(original[1:], aware[1:])
        self.assertIn(SYSTEM_ASR_AWARE, aware[0]["content"])
        self.assertNotIn(SYSTEM_ASR_AWARE, original[0]["content"])
        self.assertNotIn("light.", SYSTEM_ASR_AWARE)

    def test_native_runner_uses_opt_in_prompt_without_extra_calls(self):
        backend = NativeBackend(["Done"])
        env = FakeEnv()
        prediction, trace = run_agent(
            item(), CATALOG, env, backend, asr_aware_prompt=True
        )
        self.assertIn(SYSTEM_ASR_AWARE, backend.messages[0][0]["content"])
        self.assertEqual(prediction["tool_calls"], [])
        self.assertEqual(trace["stop_reason"], "final_text")

    def test_cli_defaults_off_and_can_enable_one_factor(self):
        parse = test_gates_v4.V4CliTests().parse_infer
        self.assertFalse(parse([]).asr_aware_prompt)
        self.assertTrue(parse(["--asr-aware-prompt"]).asr_aware_prompt)
        self.assertEqual(parse([]).min_generation_seconds, 0)
