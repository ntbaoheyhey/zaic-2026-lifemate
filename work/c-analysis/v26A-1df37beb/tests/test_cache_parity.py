import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "cache_parity", Path(__file__).resolve().parents[1] / "scripts/cache_parity.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class CacheParityTests(unittest.TestCase):
    def test_real_mismatch_fails_even_when_final_predictions_match(self):
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder) / "cached", Path(folder) / "uncached"
            for prefix, off in [(a, False), (b, True)]:
                traces = [
                    {
                        "id": str(i),
                        "stop_reason": "done",
                        "trace": [
                            {
                                "step": 0,
                                "model_output": '{"done":true}',
                                "cached_prompt_tokens": 0 if off else 10,
                            }
                        ],
                    }
                    for i in range(10)
                ]
                Path(str(prefix) + ".traces.jsonl").write_text(
                    "".join(json.dumps(r) + "\n" for r in traces)
                )
                Path(str(prefix) + ".jsonl").write_text(
                    "".join(
                        json.dumps(
                            {"id": str(i), "tool_calls": [], "state_hash": "synthetic"}
                        )
                        + "\n"
                        for i in range(10)
                    )
                )
                Path(str(prefix) + ".run.json").write_text(
                    json.dumps(
                        {
                            "config": {"no_prefix_cache": off, "output": str(prefix)},
                            "source_sha256": {},
                            "dataset_sha256": "x",
                            "selection_sha256": "y",
                            "models": {},
                        }
                    )
                )
            self.assertTrue(module.compare(a, b)["passed"])
            file = Path(str(b) + ".traces.jsonl")
            rows = [json.loads(s) for s in file.read_text().splitlines()]
            rows[0]["trace"][0]["model_output"] = "Different output"
            file.write_text("".join(json.dumps(r) + "\n" for r in rows))
            result = module.compare(a, b)
            self.assertFalse(result["passed"])
            self.assertEqual(result["equal_steps"], 9)
            self.assertTrue(result["predictions_identical"])

    def test_batch_events_do_not_count_as_extra_model_generations(self):
        event = {"step": 0, "model_output": "synthetic"}
        self.assertEqual(
            module.outputs_by_step({"trace": [event, event]}), {0: "synthetic"}
        )
