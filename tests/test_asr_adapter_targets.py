import unittest

from asr_cuda_eval import adapter_targets_match


class AdapterTargetTests(unittest.TestCase):
    def test_peft_compacted_suffixes_cover_the_same_layers(self):
        modules = [
            "model.layers.0.q_proj",
            "model.layers.1.q_proj",
            "model.layers.0.v_proj",
        ]
        self.assertTrue(adapter_targets_match(["q_proj", "layers.0.v_proj"], modules))
        self.assertTrue(adapter_targets_match(modules, modules))
        self.assertFalse(adapter_targets_match(["q_proj"], modules))
        self.assertFalse(
            adapter_targets_match(["q_proj", "v_proj", "no_layer"], modules)
        )
        self.assertFalse(adapter_targets_match(["proj"], modules))
        self.assertFalse(adapter_targets_match("q_proj", modules))


if __name__ == "__main__":
    unittest.main()
