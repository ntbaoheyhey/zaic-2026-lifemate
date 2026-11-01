import unittest

from test_baseline import CATALOG, FakeEnv, ScriptedBackend, item

from lifemate import agent, baseline_agent
from lifemate.backends import MLXBackend


class TelemetryTests(unittest.TestCase):
    def test_cache_disable_clears_every_completion_and_resets_stale_metrics(self):
        backend = MLXBackend.__new__(MLXBackend)
        backend.use_prefix_cache = False
        for _ in range(2):
            backend.cached_tokens, backend.prompt_cache = [1, 2], object()
            backend.last_finish_reason = "length"
            backend.begin_completion()
            self.assertEqual(backend.cached_tokens, [])
            self.assertIsNone(backend.prompt_cache)
            self.assertIsNone(backend.last_finish_reason)
        backend.use_prefix_cache = True
        backend.cached_tokens = [1, 2]
        backend.begin_completion()
        self.assertEqual(backend.cached_tokens, [1, 2])

    def test_controllers_record_generation_and_actual_call_counts(self):
        for module in [agent, baseline_agent]:
            with self.subTest(module=module.__name__):
                backend = ScriptedBackend(
                    ['{"name":"light.list","arguments":{}}', '{"done":true}']
                )
                backend.last_finish_reason = "stop"
                backend.last_generated_tokens = 10
                backend.last_prefill_seconds = 0.2
                backend.last_generate_seconds = 0.3
                prediction, trace = module.run_agent(
                    item(), CATALOG, FakeEnv(), backend
                )
                self.assertEqual(len(prediction["tool_calls"]), 1)
                self.assertEqual(trace["executed_call_count"], 1)
                for event in trace["trace"]:
                    self.assertEqual(event["generated_tokens"], 10)
                    self.assertEqual(event["finish_reason"], "stop")
                    self.assertEqual(event["executed_call_count"], 1)
