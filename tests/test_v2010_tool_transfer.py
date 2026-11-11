import base64
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from v208_merge_worker import probe_spec
from v2010_tool_transfer import (
    ADAPTER,
    CONTROLLER,
    PROJECTIONS,
    REVISION,
    WEIGHTS_SHA256,
    merge_projections,
    validate_inputs,
    validate_source,
    verdict,
)


class ExternalToolPilotTests(unittest.TestCase):
    def test_actual_worker_reaches_download_without_installed_project(self):
        repo = Path(__file__).resolve().parents[1]
        paths = list((repo / "src/lifemate").rglob("*.py"))
        paths += [
            repo / "scripts" / (name + ".py")
            for name in (
                "v2010_tool_transfer",
                "v20_g0_cuda",
                "submission_runtime",
                "v20_train_core",
                "v208_merge_probe",
            )
        ]
        files = {str(p.relative_to(repo)): p.read_bytes() for p in paths}
        plan = {
            "job": "isolated-i20",
            "initiative": "I20",
            "authorization": "USER PRE-APPROVED v20.6",
            "training": False,
            "hard_wall_seconds": 3600,
            "model": {"base_model": "Qwen/Qwen3-4B-Instruct-2507"},
            "adapter_source": {"base_model": ADAPTER, "base_revision": REVISION},
            "adapter_sha256": {"adapter_model.safetensors": WEIGHTS_SHA256},
            "packages": {},
            "files": {k: base64.b64encode(v).decode() for k, v in files.items()},
            "pins": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
        }
        harness = """
import runpy, sys, types
from pathlib import Path
from unittest.mock import patch

root, worker = map(Path, sys.argv[1:])
namespace = runpy.run_path(str(worker))
main = namespace['main']
def mapped(value):
    value = str(value)
    return root / value.removeprefix('/kaggle/') if value.startswith('/kaggle/') else Path(value)
main.__globals__['Path'] = mapped
sys.modules['huggingface_hub'] = types.SimpleNamespace(snapshot_download=None)
sys.modules['transformers'] = types.SimpleNamespace(AutoTokenizer=None)
def stop_at_download(*args):
    import lifemate.run_io
    assert Path(lifemate.run_io.__file__).is_relative_to(root / 'temp/isolated-i20/src')
    print('REACHED_PINNED_DOWNLOAD')
    raise SystemExit(0)
sys.modules['v20_model_download'] = types.SimpleNamespace(download_model=stop_at_download)
sys.argv = [str(worker), '--plan', str(root / 'plan.json')]
with patch('subprocess.run'):
    main()
raise AssertionError('Worker did not reach the model download boundary')
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "working").mkdir()
            (root / "plan.json").write_text(json.dumps(plan))
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-S",
                    "-c",
                    harness,
                    str(root),
                    str(repo / "scripts/v208_merge_worker.py"),
                ],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("REACHED_PINNED_DOWNLOAD", result.stdout)

    def test_fixed_adapter_identity_and_budget(self):
        plan = {
            "initiative": "I20",
            "authorization": "USER PRE-APPROVED v20.6",
            "training": False,
            "hard_wall_seconds": 3600,
            "model": {"base_model": "Qwen/Qwen3-4B-Instruct-2507"},
            "adapter_source": {"base_model": ADAPTER, "base_revision": REVISION},
            "adapter_sha256": {"adapter_model.safetensors": WEIGHTS_SHA256},
        }
        validate_source(plan)
        self.assertEqual(probe_spec(plan), (3600, "v2010_tool_transfer.py"))
        for change in (
            {"training": True},
            {"hard_wall_seconds": 3601},
            {"adapter_source": {"base_model": ADAPTER, "base_revision": "main"}},
            {"adapter_sha256": {"adapter_model.safetensors": "other"}},
        ):
            with self.assertRaises(ValueError):
                validate_source({**plan, **change})

    def test_only_visible_fixed_h50_and_original_controller(self):
        ids = [str(i) for i in range(50)]
        config = {
            "initiative": "I20",
            "training": False,
            "sample_ids": ids,
            "controller": dict(CONTROLLER),
        }
        evaluation = {
            "panels": {"h50": ids},
            "initial_state_hashes": dict.fromkeys(ids, "hash"),
        }
        rows = [{"id": sid} for sid in ids]
        self.assertEqual(validate_inputs(config, evaluation, rows), ids)
        for mutation in (
            lambda c, e, r: r[0].update(tool_calls=[]),
            lambda c, e, r: r.reverse(),
            lambda c, e, r: c["controller"].update(timeout=31),
            lambda c, e, r: c["controller"].update(fewshot_token_budget=2048),
            lambda c, e, r: e["initial_state_hashes"].pop("0"),
        ):
            changed = copy.deepcopy((config, evaluation, rows))
            mutation(*changed)
            with self.assertRaises(ValueError):
                validate_inputs(*changed)

    def test_full_gate_is_not_granted_by_pilot(self):
        control = {
            "complete": True,
            "score": 61.86666666666668,
            "execution_errors": 0,
            "timeouts": 1,
        }
        good = {**control, "score": control["score"] + 3}
        report = verdict(good, control, 0.9, 3500)
        self.assertEqual(report["status"], "PASS_I20_PILOT")
        self.assertFalse(report["g1_pass"])
        self.assertFalse(report["g3_recipe_eligible"])
        self.assertFalse(report["promotion"])
        for change in (
            {"score": 64},
            {"timeouts": 2},
            {"execution_errors": 1},
            {"complete": False},
        ):
            self.assertFalse(
                verdict({**good, **change}, control, 0.9, 3500)[
                    "full_heldout_evaluation_eligible"
                ]
            )

    def test_numerical_projection_merge_preserves_tied_head_and_logits(self):
        try:
            import torch
            from peft import LoraConfig, get_peft_model
            from transformers import Qwen3Config, Qwen3ForCausalLM
        except ImportError:
            self.skipTest("Optional CPU Torch/PEFT dependency")
        torch.manual_seed(7)
        model = Qwen3ForCausalLM(
            Qwen3Config(
                vocab_size=128,
                hidden_size=32,
                intermediate_size=64,
                num_hidden_layers=1,
                num_attention_heads=2,
                num_key_value_heads=2,
                head_dim=16,
                tie_word_embeddings=True,
            )
        )
        model = get_peft_model(
            model,
            LoraConfig(
                r=16,
                lora_alpha=32,
                target_modules=sorted(PROJECTIONS),
                lora_dropout=0,
                bias="none",
                task_type="CAUSAL_LM",
            ),
        ).eval()
        with torch.no_grad():
            for name, parameter in model.named_parameters():
                if "lora_B" in name:
                    parameter.normal_(0, 0.01)
            tokens = torch.tensor([[4, 6, 19, 23]])
            before = model(tokens).logits
            merged, receipt = merge_projections(model)
            after = merged(tokens).logits
        self.assertTrue(receipt["tied"])
        torch.testing.assert_close(before, after, rtol=1e-4, atol=1e-6)


if __name__ == "__main__":
    unittest.main()
