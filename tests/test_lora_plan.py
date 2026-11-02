import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_lora_plan import ATTENTION, LINEAR_ATTENTION, MLP, plan_modules


class LoRAPlanTests(unittest.TestCase):
    def fixture(self):
        config = {
            "model_type": "qwen3_5",
            "text_config": {"num_hidden_layers": 4, "full_attention_interval": 2},
            "quantization": {"bits": 4, "group_size": 64, "mode": "affine"},
        }
        tensors = {}
        for layer in range(4):
            keys = ATTENTION if (layer + 1) % 2 == 0 else LINEAR_ATTENTION
            for key in keys | MLP:
                prefix = f"language_model.model.layers.{layer}.{key}"
                tensors[prefix + ".weight"] = {"shape": [32, 8], "dtype": "U32"}
                tensors[prefix + ".scales"] = {"shape": [32, 1], "dtype": "BF16"}
        return config, tensors

    def test_half_layers_projection_dimensions_and_alpha_scaling(self):
        config, tensors = self.fixture()
        plan = plan_modules(config, tensors)
        self.assertEqual(plan["num_layers"], 2)
        self.assertEqual(plan["module_count"], 15)
        self.assertEqual(plan["planned_adapter_parameters"], 15 * 16 * (64 + 32))
        self.assertEqual(plan["lora_parameters"]["scale"], 2)
        self.assertEqual({m["layer"] for m in plan["modules"]}, {2, 3})
        self.assertEqual(plan["modules"][0]["lora_a_shape"], [64, 16])
        self.assertEqual(plan["modules"][0]["lora_b_shape"], [16, 32])

    def test_missing_projection_or_bad_packing_is_rejected(self):
        config, tensors = self.fixture()
        key = "language_model.model.layers.2.linear_attn.in_proj_qkv.weight"
        for change in ("missing", "bad_scales", "not_matrix"):
            changed = copy.deepcopy(tensors)
            if change == "missing":
                del changed[key]
            elif change == "bad_scales":
                changed[key.removesuffix(".weight") + ".scales"]["shape"] = [32, 2]
            else:
                changed[key]["shape"] = [32, 8, 1]
            with self.subTest(change=change), self.assertRaises(ValueError):
                plan_modules(config, changed)

    def test_bf16_dimensions_and_invalid_layer_selection(self):
        config, tensors = self.fixture()
        for name, spec in tensors.items():
            if name.endswith(".weight"):
                spec.update(dtype="BF16", shape=[32, 64])
        self.assertEqual(
            plan_modules(config, tensors)["planned_adapter_parameters"], 23040
        )
        for count in (0, -1, 5, True):
            with self.subTest(count=count), self.assertRaises(ValueError):
                plan_modules(config, tensors, num_layers=count)


if __name__ == "__main__":
    unittest.main()
