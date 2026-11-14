"""Check the memory repair preserves exact resume and training arithmetic."""

import ast
import base64
import copy
import hashlib
import tempfile
import unittest
from pathlib import Path

import v22_training
from v22_assets import expand_assets, externalize
from v22_training import training_saved_tensors
from v26a_continue import cpu_offload_runtime

try:
    import torch
except ImportError:
    torch = None


class OffloadContractTests(unittest.TestCase):
    def test_legacy_default_and_invalid_configuration(self):
        with training_saved_tensors({}):
            pass
        for value in (1, "true", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                training_saved_tensors({"activation_cpu_offload": value})

    def test_runtime_replacement_preserves_data_resume_and_optimizer_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            trainer = Path(v22_training.__file__).read_bytes()
            (root / "scripts/v22_training.py").write_bytes(trainer)
            payloads = {
                "scripts/v22_training.py": b"prior trainer",
                "scripts/v22_worker.py": b"unchanged worker",
                "pools/G1_MIX.jsonl": b"unchanged approved rows",
                "evaluation/manifest.json": b"unchanged evaluation",
            }
            plan = {
                "files": {k: base64.b64encode(v).decode() for k, v in payloads.items()},
                "pins": {k: hashlib.sha256(v).hexdigest() for k, v in payloads.items()},
                "config": {
                    "arm": {"seed": 1, "learning_rate": 1.25e-5},
                    "pool_pins": {"G1_MIX": "approved"},
                    "charged_seconds": 8200,
                    "planned_updates": 650,
                },
                "resume": {"receipt_sha256": "fixed", "next_position": {"cursor": 360}},
                "pilot_gate": {"verdict": "PASS"},
                "hard_wall_seconds": 39600,
            }
            original = copy.deepcopy(plan)
            repaired = cpu_offload_runtime(plan, root)
            packed = externalize(repaired, root / "assets")
            restored = expand_assets(packed, root / "assets")
            self.assertEqual(plan, original)
            self.assertEqual(restored["resume"], original["resume"])
            self.assertEqual(restored["pilot_gate"], original["pilot_gate"])
            self.assertEqual(
                restored["hard_wall_seconds"], original["hard_wall_seconds"]
            )
            self.assertEqual(
                {
                    k: v
                    for k, v in restored["config"].items()
                    if k != "activation_cpu_offload"
                },
                original["config"],
            )
            self.assertIs(restored["config"]["activation_cpu_offload"], True)
            self.assertEqual(
                [
                    k
                    for k in restored["pins"]
                    if restored["pins"][k] != original["pins"][k]
                ],
                ["scripts/v22_training.py"],
            )
            for name in payloads.keys() - {"scripts/v22_training.py"}:
                self.assertEqual(restored["files"][name], original["files"][name])


@unittest.skipIf(torch is None, "Optional CPU Torch parity dependencies")
class OffloadArithmeticTests(unittest.TestCase):
    def test_actual_trainer_checkpoint_lora_gradients_and_adam_are_identical(self):
        from peft import LoraConfig, get_peft_model
        from peft.helpers import disable_input_dtype_casting
        from transformers import Qwen3Config, Qwen3ForCausalLM
        from v20_g0_cuda import assistant_logits

        torch.set_num_threads(2)
        torch.manual_seed(2026)
        cfg = Qwen3Config(
            vocab_size=64,
            hidden_size=32,
            intermediate_size=64,
            num_hidden_layers=2,
            num_attention_heads=4,
            num_key_value_heads=2,
            head_dim=8,
            max_position_embeddings=128,
            tie_word_embeddings=True,
        )
        base = Qwen3ForCausalLM(cfg).half()
        names = [n for n, m in base.named_modules() if isinstance(m, torch.nn.Linear)]
        model = get_peft_model(
            base,
            LoraConfig(
                task_type="CAUSAL_LM",
                r=4,
                lora_alpha=8,
                lora_dropout=0,
                target_modules=names,
                bias="none",
            ),
        )
        with torch.no_grad():
            for name, parameter in model.named_parameters():
                if "lora_B" in name:
                    parameter.normal_(std=0.02)
        rows = []
        for length in (31, 63):
            ids = torch.randint(0, 64, (length,)).tolist()
            rows.append({"input_ids": ids, "labels": [-100] * 7 + ids[7:]})

        tree = ast.parse(Path(v22_training.__file__).read_text())
        block = next(
            n
            for n in ast.walk(tree)
            if isinstance(n, ast.For)
            and isinstance(n.target, ast.Name)
            and n.target.id == "position"
        )
        for node in ast.walk(block):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "autocast"
            ):
                node.args[0] = ast.Constant(value="cpu")
        code = compile(
            ast.fix_missing_locations(ast.Module(body=[block], type_ignores=[])),
            "actual-training-microbatch",
            "exec",
        )
        observations = []
        for enabled in (False, True):
            candidate = copy.deepcopy(model)
            candidate.gradient_checkpointing_enable(
                gradient_checkpointing_kwargs={"use_reentrant": False}
            )
            candidate.enable_input_require_grads()
            candidate.config.use_cache = False
            candidate.train()
            trained = [p for p in candidate.parameters() if p.requires_grad]
            for parameter in trained:
                parameter.data = parameter.data.float()
            optimizer = torch.optim.AdamW(trained, lr=1.25e-5, weight_decay=0)
            scaler = torch.amp.GradScaler("cpu", init_scale=256.0)
            logits = []

            def observe(current, row, captured=logits):
                output, targets = assistant_logits(current, row)
                captured.append(output.detach().clone())
                return output, targets

            scope = {
                "model": candidate,
                "config": {"activation_cpu_offload": enabled},
                "positions": list(range(len(rows))),
                "rows": rows,
                "losses": [],
                "torch": torch,
                "math": __import__("math"),
                "scaler": scaler,
                "state": {"nonfinite_loss": False},
                "assistant_logits": observe,
                "disable_input_dtype_casting": disable_input_dtype_casting,
                "training_saved_tensors": training_saved_tensors,
            }
            torch.manual_seed(17)
            exec(code, scope)  # noqa: S102 - Exercise the actual local trainer block.
            self.assertFalse(scope["state"]["nonfinite_loss"])
            scaler.unscale_(optimizer)
            gradients = [p.grad.detach().clone() for p in trained]
            self.assertTrue(all(torch.isfinite(g).all() for g in gradients))
            self.assertTrue(all(g.dtype == torch.float32 for g in gradients))
            torch.nn.utils.clip_grad_norm_(trained, 1.0)
            scaler.step(optimizer)
            scaler.update()
            observations.append(
                {
                    "logits": logits,
                    "losses": scope["losses"],
                    "gradients": gradients,
                    "weights": [p.detach().clone() for p in trained],
                    "optimizer": optimizer.state_dict(),
                    "rng": torch.get_rng_state(),
                }
            )
        before, after = observations
        self.assertEqual(before["losses"], after["losses"])
        self.assertTrue(torch.equal(before["rng"], after["rng"]))
        for field in ("logits", "gradients", "weights"):
            self.assertTrue(
                all(
                    torch.equal(a, b)
                    for a, b in zip(before[field], after[field], strict=True)
                ),
                field,
            )
        self.assertEqual(
            before["optimizer"]["param_groups"], after["optimizer"]["param_groups"]
        )
        for key, state in before["optimizer"]["state"].items():
            for name, tensor in state.items():
                self.assertTrue(
                    torch.equal(tensor, after["optimizer"]["state"][key][name])
                )


if __name__ == "__main__":
    unittest.main()
