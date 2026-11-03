import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from asr_eval_cpu import CPUASR, register
from detach_job import detach


class CPUASRTests(unittest.TestCase):
    def runtime(self, device="cpu", count=7):
        tensor = Mock(device=SimpleNamespace(type=device))
        tensor.numel.return_value = count
        model = Mock()
        model.eval.return_value = model
        model.parameters.return_value = [tensor]
        transformers = SimpleNamespace(
            AutoProcessor=Mock(), AutoModelForMultimodalLM=Mock()
        )
        transformers.AutoModelForMultimodalLM.from_pretrained.return_value = model
        torch = Mock(float32="float32")
        return torch, transformers

    def test_load_is_offline_explicit_cpu_and_full_precision(self):
        torch, transformers = self.runtime()
        with patch.dict(sys.modules, {"torch": torch, "transformers": transformers}):
            backend = CPUASR("synthetic-model", 7)
        args = transformers.AutoModelForMultimodalLM.from_pretrained.call_args.kwargs
        self.assertEqual(args["device_map"], "cpu")
        self.assertEqual(args["dtype"], "float32")
        self.assertTrue(args["local_files_only"])
        self.assertFalse(args["trust_remote_code"])
        torch.set_num_threads.assert_called_once_with(2)
        torch.set_num_interop_threads.assert_called_once_with(1)
        with self.assertRaises(ValueError):
            backend.transcribe("synthetic.wav", context="must not reach model")

    def test_non_cpu_residency_and_wrong_tensor_count_are_rejected(self):
        for device, count in [("mps", 7), ("cuda", 7), ("cpu", 8)]:
            torch, transformers = self.runtime(device, count)
            with (
                self.subTest(device=device, count=count),
                patch.dict(sys.modules, {"torch": torch, "transformers": transformers}),
                self.assertRaises(ValueError),
            ):
                CPUASR("synthetic-model", 7)

    def test_cpu_registration_preserves_model_lane_and_reservations(self):
        state = {
            "running_jobs": [{"id": "other-model"}],
            "reservations": [{"id": "other", "status": "active"}],
        }
        before = copy.deepcopy(state)
        result = register(state, "cpu-asr", ["cpu-eval"], "outputs/synthetic")
        for key in before:
            self.assertEqual(result[key], before[key])
        with self.assertRaisesRegex(ValueError, "already active"):
            register(state, "second", [], "outputs/second")

    def test_detach_exception_cannot_launch_arbitrary_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = root / "state.json"
            state.write_text(json.dumps({"running_jobs": []}))
            for command in [
                ["python", "train.py", "--id", "cpu"],
                ["python", "scripts/asr_eval_cpu.py", "--id", "wrong"],
            ]:
                with self.assertRaisesRegex(ValueError, "audited ASR"):
                    detach(command, root / "log", state, "cpu", lane="cpu-asr")


if __name__ == "__main__":
    unittest.main()
