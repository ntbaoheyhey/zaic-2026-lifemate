import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from export_completed_asr_lora import completed_checkpoint, normalize_generation


class ExportTests(unittest.TestCase):
    def test_reject_unfinished_epoch_and_changed_provenance(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cp = root / "checkpoint-10"
            cp.mkdir()
            record = {"checkpoint": cp.name, "provenance": {"trainer": "pinned"}}
            state = {
                "global_step": 9,
                "max_steps": 10,
                "epoch": 0.9,
                "best_model_checkpoint": str(cp),
                "best_metric": 0.5,
            }
            (root / "run.json").write_text(json.dumps(record))
            (cp / "trainer_state.json").write_text(json.dumps(state))
            (cp / "lifemate-provenance.json").write_text(
                json.dumps(record["provenance"])
            )
            (cp / "adapter_model.safetensors").touch()
            with self.assertRaisesRegex(ValueError, "not completed"):
                completed_checkpoint(root)
            state.update(global_step=10, epoch=1)
            (cp / "trainer_state.json").write_text(json.dumps(state))
            self.assertEqual(completed_checkpoint(root)[2], cp)
            (cp / "lifemate-provenance.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "provenance differ"):
                completed_checkpoint(root)

    def test_exports_heldout_selected_checkpoint_instead_of_last_or_failed_partial(
        self,
    ):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            provenance = {"trainer": "fixed", "config": {"epochs": 2}}
            record = {
                "status": "complete",
                "checkpoint": "checkpoint-150",
                "provenance": provenance,
            }
            (root / "run.json").write_text(json.dumps(record))
            for step in (50, 150):
                cp = root / f"checkpoint-{step}"
                cp.mkdir()
                (cp / "trainer_state.json").write_text(
                    json.dumps(
                        {
                            "global_step": step,
                            "max_steps": 200,
                            "epoch": step / 100,
                            "best_model_checkpoint": "/kaggle/working/checkpoint-50",
                            "best_metric": 0.4,
                        }
                    )
                )
                (cp / "lifemate-provenance.json").write_text(json.dumps(provenance))
                (cp / "adapter_model.safetensors").write_bytes(b"adapter")
            self.assertEqual(completed_checkpoint(root)[2].name, "checkpoint-50")
            record["status"] = "failed"
            (root / "run.json").write_text(json.dumps(record))
            with self.assertRaisesRegex(ValueError, "not completed"):
                completed_checkpoint(root)

    def test_generation_fix_keeps_greedy_and_validates(self):
        class Config:
            do_sample = False
            temperature = 0.000001
            top_p = 0.9
            top_k = 50
            eos_token_id = 17

            def validate(self, strict):
                self.validated = strict and self.temperature is None

        config = Config()
        normalize_generation(config)
        self.assertFalse(config.do_sample)
        self.assertTrue(config.validated)
        self.assertEqual(config.eos_token_id, 17)
        config.do_sample = True
        with self.assertRaises(ValueError):
            normalize_generation(config)
