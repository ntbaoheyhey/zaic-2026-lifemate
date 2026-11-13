import unittest

from v22_asr_train import adapter_recipe, qwen_modules, select_records


class TrainTests(unittest.TestCase):
    def test_crossfit_and_screen_exclude_source_and_bytes(self):
        rows = [
            {
                "clip": f"c{i}",
                "source_id": f"s{i}",
                "sha256": f"h{i}",
                "fold": i % 2,
                "split": "ASR_DEV" if i < 2 else "ASR_TRAIN",
            }
            for i in range(6)
        ]
        train, dev = select_records(rows)
        self.assertEqual(len(train), 4)
        self.assertEqual(len(dev), 2)
        for fold in (0, 1):
            train, dev = select_records(rows, "crossfit", fold)
            self.assertTrue(all(r["fold"] != fold for r in train))
            self.assertTrue(all(r["fold"] == fold for r in dev))
        rows[-1]["sha256"] = rows[0]["sha256"]
        with self.assertRaises(ValueError):
            select_records(rows)

    def test_qwen_targets_both_encoder_and_decoder(self):
        encoder = "model.audio_tower.layers.0.fc1"
        decoder = "model.language_model.layers.2.self_attn.q_proj"
        self.assertEqual(
            qwen_modules([encoder, decoder, "lm_head"]), [encoder, decoder]
        )
        with self.assertRaises(ValueError):
            qwen_modules([decoder])

    def test_fallback_retains_asr2_decoder_recipe(self):
        encoder = "model.audio_tower.layers.0.fc1"
        decoder = "model.language_model.layers.2.self_attn.q_proj"
        recipe = adapter_recipe("ASR2", [encoder, decoder, "lm_head"])
        self.assertEqual(
            recipe, {"r": 8, "lora_alpha": 16, "target_modules": [decoder]}
        )
        self.assertEqual(adapter_recipe("Q-X", [encoder, decoder])["r"], 64)


if __name__ == "__main__":
    unittest.main()
