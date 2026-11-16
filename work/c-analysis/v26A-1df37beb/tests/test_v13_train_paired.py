"""Fail-closed local preparation boundaries; no torch or model import needed."""

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from multi_epoch_plan import build_plan
from v13_train_paired import (
    REVIEWED_SOURCES,
    member,
    prepare_examples,
    require_approval,
    verify_bundle,
    verify_configuration,
)


def sha(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


class Tokenizer:
    def encode(self, text, add_special_tokens):
        assert add_special_tokens is False
        return list(text.encode())


class PairedPreparationTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {
                "id": str(i),
                "source_id": str(i),
                "prompt": "ab",
                "completion": "c" * (i + 1),
                "prompt_tokens": 2,
                "completion_tokens": i + 1,
                "total_tokens": i + 3,
            }
            for i in range(3)
        ]
        self.plan = build_plan(
            [{k: r[k] for k in ["id", "source_id"]} for r in self.rows],
            epochs=1,
            accumulation=2,
            seed=2026,
            peak_lr=1e-4,
            pins={k: "a" * 64 for k in ["data", "code", "render"]},
        )
        self.config = {
            "training_demo_policy": "e5",
            "context_limit": 10,
            "data": {"rows": 3, "sources": 3, "targets": 6},
        }
        self.proofs = []
        for row in self.rows:
            prefix = list(row["prompt"].encode())
            target = list(row["completion"].encode())
            self.proofs.append(
                {
                    "id": row["id"],
                    "arm": "e5",
                    "offset": 2,
                    "length": len(prefix + target),
                    "prompt_sha256": hashlib.sha256(row["prompt"].encode()).hexdigest(),
                    "completion_sha256": hashlib.sha256(
                        row["completion"].encode()
                    ).hexdigest(),
                    "tokens_sha256": sha(prefix + target),
                    "prompt_ids_sha256": sha(prefix),
                    "completion_ids_sha256": sha(target),
                    "demonstration_sources": [],
                }
            )

    def prepare(self, **kw):
        args = {
            "rows": self.rows,
            "tokenizer": Tokenizer(),
            "config": self.config,
            "plan": self.plan,
            "eligible": ["0", "1", "2"],
            "journal": self.proofs,
        }
        return prepare_examples(**(args | kw))

    def test_complete_tokens_offsets_and_order(self):
        self.assertEqual(
            self.prepare(),
            [([97, 98, 99], 2), ([97, 98, 99, 99], 2), ([97, 98, 99, 99, 99], 2)],
        )

    def test_same_length_mutated_completion_and_tokenizer_refused(self):
        rows = copy.deepcopy(self.rows)
        rows[0]["completion"] = "d"
        with self.assertRaisesRegex(ValueError, "token identity"):
            self.prepare(rows=rows)

        class Changed(Tokenizer):
            def encode(self, text, add_special_tokens):
                return [x + 1 for x in super().encode(text, add_special_tokens)]

        with self.assertRaisesRegex(ValueError, "token identity"):
            self.prepare(tokenizer=Changed())

    def test_dropped_long_rows_and_loss_boundary_refused(self):
        config = copy.deepcopy(self.config)
        config["context_limit"] = 4
        with self.assertRaisesRegex(ValueError, "Dropping"):
            self.prepare(config=config)
        proofs = copy.deepcopy(self.proofs)
        proofs[0]["offset"] = 1
        with self.assertRaisesRegex(ValueError, "loss boundary"):
            self.prepare(journal=proofs)

    def test_wrong_order_source_membership_and_coverage_refused(self):
        with self.assertRaisesRegex(ValueError, "Ordered"):
            self.prepare(rows=list(reversed(self.rows)))
        with self.assertRaisesRegex(ValueError, "outside"):
            self.prepare(eligible=["0", "1"])
        config = copy.deepcopy(self.config)
        config["data"]["targets"] = 7
        with self.assertRaisesRegex(ValueError, "coverage"):
            self.prepare(config=config)

    def test_missing_duplicate_proof_and_demo_leaks_refused(self):
        for proofs in [self.proofs[:-1], self.proofs + [self.proofs[0]]]:
            with self.assertRaises(ValueError):
                self.prepare(journal=proofs)
        for source in ["0", "heldout"]:
            proofs = copy.deepcopy(self.proofs)
            proofs[0]["demonstration_sources"] = [source]
            with self.assertRaisesRegex(ValueError, "demonstration"):
                self.prepare(journal=proofs)

    def test_all_explicit_launch_gates_are_required(self):
        approved = {
            "approved_by": "ARCH",
            "scope": "paired-original-train-execution",
            "manifest_sha256": "f" * 64,
            "launch_approved": True,
            "target_route_approved": True,
            "numerical_readiness_passed": True,
            "arms": ["e5-sequence"],
        }
        require_approval(approved, "f" * 64, "e5-sequence")
        for key in approved:
            missing = dict(approved)
            missing.pop(key)
            with self.assertRaisesRegex(ValueError, "approval required"):
                require_approval(missing, "f" * 64, "e5-sequence")
        with self.assertRaises(ValueError):
            require_approval(approved, "f" * 64, "mmr-sequence")

    def test_manifest_pin_inventory_and_paths_fail_before_reading_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "manifest.json"
            p.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "arms": {
                            k: {} for k in ["e5-sequence", "mmr-sequence", "e5-token"]
                        },
                        "files": {},
                    }
                )
            )
            with self.assertRaisesRegex(ValueError, "identity"):
                verify_bundle(root, "0" * 64)
            (root / "unlisted.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "inventory"):
                verify_bundle(root, hashlib.sha256(p.read_bytes()).hexdigest())
            for bad in ["../outside", "/outside"]:
                with self.assertRaises(ValueError):
                    member(root, bad)
            (root / "link").symlink_to(p)
            with self.assertRaises(ValueError):
                member(root, "link")

    def test_initialization_runtime_and_source_contracts_fail_closed(self):
        config = {
            "seed": 2026,
            "epochs": 1,
            "accumulation": 8,
            "initial_loss_scale": 128,
            "context_limit": 16384,
            "quantization": "nf4",
            "compute_dtype": "float16",
            "adapter_dtype": "float32",
            "gradient_checkpointing": True,
            "linear_attention_backend": "fla-0.6.0",
            "cuda_attention": "memory-efficient",
            "placement": "two-gpu-layer-split",
            "drop_truncate_policy": "refuse",
            "final_checkpoint_attempt": 307,
            "optimizer": {"name": "AdamW", "peak_lr": 1e-4, "weight_decay": 0},
            "source_sha256": {k: "a" * 64 for k in REVIEWED_SOURCES},
            "packages": {"torch": "pinned"},
            "model_files": {"weights": "a" * 64},
            "lora": {"rank": 16},
            "selected_modules": ["mock"],
            "foundation": {"revision": "fixed"},
        }
        runtime = {
            k: config[k]
            for k in ["packages", "model_files", "lora", "selected_modules"]
        }
        runtime["model"] = config["foundation"]
        verify_configuration(config, runtime)
        for key, bad in [
            ("seed", 2027),
            ("initial_loss_scale", 256),
            ("compute_dtype", "bfloat16"),
            ("placement", "auto"),
        ]:
            with self.assertRaisesRegex(ValueError, "numerical recipe"):
                verify_configuration(config | {key: bad}, runtime)
        bad = copy.deepcopy(config)
        bad["source_sha256"].pop("scripts/v13_cuda_readiness.py")
        with self.assertRaisesRegex(ValueError, "source pins"):
            verify_configuration(bad, runtime)
        bad = copy.deepcopy(config)
        bad["packages"].pop("torch")
        with self.assertRaisesRegex(ValueError, "readiness runtime"):
            verify_configuration(bad, runtime)


if __name__ == "__main__":
    unittest.main()
