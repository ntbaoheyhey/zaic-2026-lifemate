import copy
import json
import math
import struct
import tempfile
import unittest
from pathlib import Path

from convert_finetuned_llm_mlx import text_tensor_inventory, verify_text_conversion


class LLMTextInventoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source, self.output, self.control = (
            self.root / name for name in ("source", "output", "control")
        )
        self.fp16 = {
            "model.language_model.layers.0.proj.weight": ("F16", [2, 64]),
            "model.language_model.layers.0.conv1d.weight": ("F16", [4, 1, 3]),
            "model.visual.proj.weight": ("F16", [2, 64]),
        }
        self.mlx = {
            "language_model.model.layers.0.proj.weight": ("U32", [2, 8]),
            "language_model.model.layers.0.proj.scales": ("F16", [2, 1]),
            "language_model.model.layers.0.proj.biases": ("F16", [2, 1]),
            "language_model.model.layers.0.conv1d.weight": ("F16", [4, 3, 1]),
        }
        self.reference = {
            **self.mlx,
            "vision_tower.proj.weight": ("U32", [2, 8]),
            "vision_tower.proj.scales": ("F16", [2, 1]),
            "vision_tower.proj.biases": ("F16", [2, 1]),
        }
        self.save(self.source, self.fp16)
        self.save(self.output, self.mlx, quantized=True)
        self.save(self.control, self.reference, quantized=True)

    @staticmethod
    def save(directory, tensors, quantized=False):
        directory.mkdir(exist_ok=True)
        config = {"model_type": "qwen3_5"}
        if quantized:
            config["quantization"] = {"bits": 4, "group_size": 64, "mode": "affine"}
        (directory / "config.json").write_text(json.dumps(config))
        (directory / "download-manifest.json").write_text(
            json.dumps({"repo_id": "synthetic", "revision": "pinned"})
        )
        header, offset = {}, 0
        for name, (dtype, shape) in tensors.items():
            end = offset + math.prod(shape) * {"F16": 2, "U32": 4}[dtype]
            header[name] = {
                "dtype": dtype,
                "shape": shape,
                "data_offsets": [offset, end],
            }
            offset = end
        raw = json.dumps(header).encode()
        (directory / "model.safetensors").write_bytes(
            struct.pack("<Q", len(raw)) + raw + bytes(offset)
        )

    def test_standard_vision_omission_and_conv_layout_match_all_text_tensors(self):
        result = verify_text_conversion(self.source, self.output, self.control)
        self.assertEqual(result["text_parameters"], 140)
        self.assertEqual(result["source_parameters"], 268)
        self.assertEqual(result["source_excluded_parameters"], 128)
        self.assertEqual(result["control_excluded_parameters"], 128)
        self.assertEqual(result["tensor_count"], 2)

    def test_missing_text_tensor_rejected_despite_valid_quantized_files(self):
        altered = dict(self.mlx)
        del altered["language_model.model.layers.0.conv1d.weight"]
        self.save(self.output, altered, quantized=True)
        with self.assertRaisesRegex(ValueError, "names or logical shapes"):
            verify_text_conversion(self.source, self.output, self.control)

    def test_same_count_different_logical_shape_rejected(self):
        altered = copy.deepcopy(self.mlx)
        for suffix, shape in (
            ("weight", [1, 16]),
            ("scales", [1, 2]),
            ("biases", [1, 2]),
        ):
            name = "language_model.model.layers.0.proj." + suffix
            altered[name] = (altered[name][0], shape)
        self.save(self.output, altered, quantized=True)
        with self.assertRaisesRegex(ValueError, "names or logical shapes"):
            verify_text_conversion(self.source, self.output, self.control)

    def test_new_text_tensor_and_vision_in_text_only_output_rejected(self):
        altered = {**self.mlx, "unexpected.weight": ("F16", [2])}
        self.save(self.output, altered, quantized=True)
        with self.assertRaisesRegex(ValueError, "names or logical shapes"):
            verify_text_conversion(self.source, self.output, self.control)
        self.save(self.output, self.reference, quantized=True)
        with self.assertRaisesRegex(ValueError, "only runtime text"):
            verify_text_conversion(self.source, self.output, self.control)

    def test_unused_hf_mtp_is_separate_from_language_inventory(self):
        before, _ = text_tensor_inventory(self.source)
        self.save(self.source, {**self.fp16, "mtp.layers.0.weight": ("F16", [3, 4])})
        after, counts = text_tensor_inventory(self.source)
        self.assertEqual(before, after)
        self.assertEqual(counts["omitted_parameters"], 140)


if __name__ == "__main__":
    unittest.main()
