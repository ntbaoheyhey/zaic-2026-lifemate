import importlib.util
import json
import struct
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "count_model_tensors",
    Path(__file__).resolve().parents[1] / "scripts/count_model_tensors.py",
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class TensorCountTests(unittest.TestCase):
    def fixture(self, path):
        header = {
            "layer.weight": {"dtype": "U32", "shape": [2, 8], "data_offsets": [0, 64]},
            "layer.scales": {
                "dtype": "BF16",
                "shape": [2, 1],
                "data_offsets": [64, 68],
            },
            "layer.biases": {
                "dtype": "BF16",
                "shape": [2, 1],
                "data_offsets": [68, 72],
            },
            "layer.bias": {"dtype": "BF16", "shape": [2], "data_offsets": [72, 76]},
        }
        raw = json.dumps(header).encode()
        (path / "model.safetensors").write_bytes(
            struct.pack("<Q", len(raw)) + raw + b"\0" * 76
        )
        (path / "config.json").write_text(
            json.dumps(
                {"quantization": {"bits": 4, "group_size": 64, "mode": "affine"}}
            )
        )
        (path / "download-manifest.json").write_text(
            json.dumps({"base_parameter_count": 130})
        )

    def test_packed_weights_are_not_miscounted_as_32bit_parameter_slots(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            self.fixture(p)
            result = module.audit(p)
            self.assertEqual(result["unpacked_weight_and_other_elements"], 130)
            self.assertEqual(result["quantization_auxiliary_elements"], 4)
            self.assertEqual(result["conservative_elements_including_auxiliary"], 134)

    def test_incomplete_payload_cannot_pass_header_accounting(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            self.fixture(p)
            f = p / "model.safetensors"
            f.write_bytes(f.read_bytes()[:-1])
            with self.assertRaises(ValueError):
                module.audit(p)
