import sys
import tempfile
import unittest
from pathlib import Path

import torch
from peft import LoraConfig, get_peft_model

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from export_selected_llm_lora import merge_verified


class LoRAMergeTests(unittest.TestCase):
    def model(self):
        torch.manual_seed(2026)
        base = torch.nn.Sequential(torch.nn.Linear(4, 3, bias=False)).half()
        model = get_peft_model(
            base, LoraConfig(r=2, lora_alpha=4, target_modules=["0"])
        )
        layer = model.base_model.model[0]
        with torch.no_grad():
            layer.lora_A["default"].weight.fill_(0.25)
            layer.lora_B["default"].weight.fill_(0.5)
        return model

    def test_fp16_merge_matches_original_plus_cast_delta(self):
        with tempfile.TemporaryDirectory() as folder:
            checkpoint = Path(folder)
            model = self.model()
            layer = model.base_model.model[0]
            expected = layer.weight.detach().clone() + torch.full_like(
                layer.weight, 0.5
            )
            model.save_pretrained(checkpoint)
            merged, checks = merge_verified(model, checkpoint, expected_layers=1)
            self.assertTrue(torch.equal(merged[0].weight, expected))
            self.assertEqual(list(checks), ["0.weight"])

    def test_changed_loaded_adapter_and_incomplete_target_inventory_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            checkpoint = Path(folder)
            model = self.model()
            model.save_pretrained(checkpoint)
            with self.assertRaisesRegex(ValueError, "layer count"):
                merge_verified(model, checkpoint, expected_layers=2)
            with torch.no_grad():
                model.base_model.model[0].lora_B["default"].weight.add_(1)
            with self.assertRaisesRegex(ValueError, "loaded exactly"):
                merge_verified(model, checkpoint, expected_layers=1)
