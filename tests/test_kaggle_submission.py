import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from kaggle_submission_entrypoint import warmup_backend
from kaggle_submission_job import accept_smoke, inference_command


class KaggleSubmissionTests(unittest.TestCase):
    def test_public_command_preserves_the_gate_dtype_and_legacy_entrypoint(self):
        backend = {
            "entrypoint": "scripts/cuda_cached.py",
            "cuda_attention": "memory-efficient",
        }
        self.assertNotIn("--cuda-dtype", inference_command(Path("package"), backend))
        command = inference_command(
            Path("package"), {**backend, "cuda_dtype": "float16"}
        )
        self.assertEqual(command[-2:], ["--cuda-dtype", "float16"])
        with self.assertRaises(ValueError):
            inference_command(Path("package"), {**backend, "cuda_dtype": "invalid"})

    def test_warmup_uses_only_synthetic_text_and_no_tools(self):
        backend = Mock()
        warmup_backend(backend)
        self.assertEqual(backend.complete.call_count, 2)
        for call in backend.complete.call_args_list:
            self.assertEqual(set(call.kwargs), {"max_tokens", "deadline"})
            self.assertEqual(call.kwargs["max_tokens"], 2)
            self.assertEqual(set(call.args[0][0]["content"].split()), {"0"})

    def test_smoke_blocks_errors_and_unknown_states_but_reports_timeouts(self):
        summary = {
            "samples": 2,
            "execution_errors": 0,
            "uncertain_tool_calls": 0,
            "validation": {"unknown_state_hashes": 0},
            "timeouts": 0,
        }
        self.assertEqual(accept_smoke(summary), "PASS")
        self.assertEqual(
            accept_smoke({**summary, "timeouts": 2}), "PASS_WITH_TIMEOUT_WARNINGS"
        )
        for field in ("samples", "execution_errors", "uncertain_tool_calls"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                accept_smoke({**summary, field: 1})
        with self.assertRaises(ValueError):
            accept_smoke({**summary, "validation": {"unknown_state_hashes": 1}})
