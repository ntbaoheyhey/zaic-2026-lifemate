import base64
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v20_g1_evaluate import sha
from v20_prepare_g1_eval_spec import prepare


class G1SpecTests(unittest.TestCase):
    def test_collected_epoch_binds_recipe_without_downloaded_weights(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = {
                "variant": "G1",
                "epochs": 2,
                "projected_train_seconds": 100,
                "hard_wall_seconds": 43200,
                "source_ids": ["clean"],
                "excluded_ancestry": ["heldout"],
                "controller": {"timeout": 30, "fewshot_token_budget": 0},
                "pilot_verdict": {
                    "status": "PASS",
                    "teacher_forced": {
                        "complete_sources": True,
                        "exact_action_percent": 95,
                    },
                    "panels": {"train100": {"complete": True, "score": 85}},
                },
            }
            encoded = lambda v: base64.b64encode(json.dumps(v).encode()).decode()
            plan = {
                "job": "g1-test",
                "phase": "G1",
                "pins": {},
                "files": {
                    "bundle/config.json": encoded(config),
                    "bundle/messages.jsonl": encoded({"id": "clean"}),
                },
            }
            plan_path = root / "plan.json"
            plan_path.write_text(json.dumps(plan))
            provenance = {
                "job": "g1-test",
                "file_pins": {},
                "plan_sha256": sha(plan_path),
                "base_pins": {"model.safetensors": "pinned-base"},
            }
            provenance_path = root / "input-provenance.json"
            provenance_path.write_text(json.dumps(provenance))
            folder = root / "fit/epoch-002"
            folder.mkdir(parents=True)
            record = {
                "epoch": 2,
                "complete": True,
                "skipped_steps": 4,
                "adapter_sha256": {
                    "adapter_config.json": "config-pin",
                    "adapter_model.safetensors": "adapter-pin",
                },
            }
            (folder / "progress.json").write_text(json.dumps(record))
            bundle = root / "bundle"
            bundle.mkdir()
            (bundle / "manifest.json").write_text('{"panels":{}}')
            asr = root / "asr.json"
            asr.write_text(
                json.dumps(
                    {
                        "training_completed": True,
                        "files_sha256": {"model.safetensors": "asr2-pin"},
                    }
                )
            )
            spec = prepare(
                root, plan_path, "epoch-002", bundle, asr, 0.75, root / "spec.json"
            )
            self.assertEqual(spec["skipped_steps"], 4)
            self.assertEqual(spec["controller"]["fewshot_token_budget"], 0)
            self.assertEqual(spec["base_sha256"], provenance["base_pins"])
            self.assertEqual(spec["adapter_directory"], "fit/epoch-002")
            self.assertFalse((folder / "adapter_model.safetensors").exists())
            self.assertNotIn("inference_transform", spec)
            merged = prepare(
                root, plan_path, "epoch-002", bundle, asr, 0.75,
                root / "merged-spec.json", inference_transform="untied-merge-i08",
            )
            self.assertEqual(merged.pop("inference_transform"), "untied-merge-i08")
            self.assertEqual(merged, spec)
            self.assertNotEqual(sha(root / "spec.json"), sha(root / "merged-spec.json"))
            cached = prepare(
                root, plan_path, "epoch-002", bundle, asr, 0.75,
                root / "cached-spec.json",
                inference_transform="untied-merge-cache-i10",
            )
            self.assertEqual(cached.pop("inference_transform"), "untied-merge-cache-i10")
            self.assertEqual(cached, spec)
            self.assertNotEqual(
                sha(root / "merged-spec.json"), sha(root / "cached-spec.json")
            )
            with self.assertRaisesRegex(ValueError, "Unregistered"):
                prepare(
                    root, plan_path, "epoch-002", bundle, asr, 0.75,
                    root / "unknown.json", inference_transform="naive-tied-merge",
                )
            with self.assertRaisesRegex(ValueError, "overwrite"):
                prepare(
                    root, plan_path, "epoch-002", bundle, asr, 0.75, root / "spec.json"
                )
            provenance["job"] = "unrelated-training"
            provenance_path.write_text(json.dumps(provenance))
            with self.assertRaisesRegex(ValueError, "approved G1"):
                prepare(
                    root, plan_path, "epoch-002", bundle, asr, 0.75, root / "other.json"
                )


if __name__ == "__main__":
    unittest.main()
