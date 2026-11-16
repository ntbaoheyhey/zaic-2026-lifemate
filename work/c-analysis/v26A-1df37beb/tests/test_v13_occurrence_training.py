"""Artificial original rows, token boundaries and occurrence provenance."""

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from multi_epoch_plan import build_plan
from v13_coverage_slots import index_corpus, paired_slots
from v13_cuda_readiness import value_sha
from v13_occurrence_training import (
    configuration,
    prepare_occurrences,
    proof_index,
    require_approval,
    resolve_rows,
    verify_local,
)


class Tokenizer:
    def encode(self, text, add_special_tokens=False):
        assert add_special_tokens is False
        return [ord(c) % 7 for c in text]


class OccurrenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "original.jsonl"
        self.rows = [
            {
                "id": "original-a",
                "source_id": "source-a",
                "prompt": "ab",
                "completion": "c",
                "prompt_tokens": 2,
                "completion_tokens": 1,
                "total_tokens": 3,
                "terminal": True,
                "input_mode": "gold",
            },
            {
                "id": "original-b",
                "source_id": "source-b",
                "prompt": "ba",
                "completion": "dd",
                "prompt_tokens": 2,
                "completion_tokens": 2,
                "total_tokens": 4,
                "terminal": False,
                "input_mode": "gold",
            },
        ]
        self.eligible = {"source-a", "source-b"}
        self.path.write_text("".join(json.dumps(r) + "\n" for r in self.rows))
        self.sha = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.proofs = {}
        for row in self.rows:
            tokens = Tokenizer().encode(row["prompt"] + row["completion"])
            self.proofs[row["id"]] = {
                "id": row["id"],
                "arm": "e5",
                "source_id": row["source_id"],
                "prompt_sha256": hashlib.sha256(row["prompt"].encode()).hexdigest(),
                "completion_sha256": hashlib.sha256(
                    row["completion"].encode()
                ).hexdigest(),
                "prompt_tokens": 2,
                "completion_tokens": len(row["completion"]),
                "total_tokens": len(tokens),
                "tokens_sha256": value_sha(tokens),
                "prompt_ids_sha256": value_sha(tokens[:2]),
                "completion_ids_sha256": value_sha(tokens[2:]),
                "offset": 2,
                "length": len(tokens),
                "demonstration_sources": [],
            }
        index = index_corpus(self.path, self.eligible, self.proofs)
        extra = copy.deepcopy(index[0])
        extra["row_id"] = "new-original"
        self.slots = paired_slots(index, index + [extra], 1, self.eligible)[0][
            "repeat-control"
        ]
        self.plan = build_plan(
            [{"id": s["id"], "source_id": s["source_id"]} for s in self.slots],
            epochs=1,
            accumulation=2,
            seed=2026,
            peak_lr=1e-4,
            pins={k: c * 64 for k, c in zip(("data", "code", "render"), "abc")},
        )

    def resolve(self):
        return resolve_rows(self.path, self.sha, self.slots, self.eligible)

    def prepare(self):
        return prepare_occurrences(
            self.resolve(),
            self.slots,
            self.plan,
            Tokenizer(),
            self.eligible,
            self.proofs,
        )

    def test_original_ids_survive_and_repeat_shares_validated_token_reference(self):
        rows = self.resolve()
        self.assertEqual(set(rows), {"original-a", "original-b"})
        examples = self.prepare()
        repeated_index = [r["row_id"] for r in self.slots[:2]].index(
            self.slots[-1]["row_id"]
        )
        self.assertIs(examples[repeated_index], examples[-1])
        self.assertEqual(len(examples), 3)
        self.assertEqual(
            self.plan.source_ids, tuple(s["source_id"] for s in self.slots)
        )

    def test_data_pin_byte_reference_and_source_drift_refuse(self):
        for key, value in [
            ("byte_offset", 1),
            ("row_sha256", "0" * 64),
            ("source_id", "heldout"),
            ("prompt_tokens", 3),
        ]:
            with self.subTest(key=key):
                old = self.slots[0][key]
                self.slots[0][key] = value
                with self.assertRaises(ValueError):
                    self.resolve()
                self.slots[0][key] = old
        self.path.write_text(self.path.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "corpus pin"):
            self.resolve()

    def test_repeated_reference_and_demo_leaks_refuse(self):
        self.slots[-1]["byte_length"] += 1
        with self.assertRaisesRegex(ValueError, "Repeated original"):
            self.resolve()
        self.slots[-1]["byte_length"] -= 1
        for demo in [["source-a"], ["heldout"]]:
            self.slots[0]["demonstration_sources"] = demo
            with self.assertRaisesRegex(ValueError, "demonstration"):
                self.resolve()

    def test_missing_duplicate_altered_occurrences_refuse(self):
        old = copy.deepcopy(self.slots)
        for change in [
            lambda: self.slots.pop(),
            lambda: self.slots[-1].update(occurrence=self.slots[0]["occurrence"]),
            lambda: self.slots[-1].update(occurrence="repeat:forged"),
            lambda: self.slots[-1].update(id="slot:forged"),
        ]:
            self.slots = copy.deepcopy(old)
            change()
            with self.assertRaises(ValueError):
                self.prepare()

    def test_complete_token_boundary_source_and_proof_drift_refuse(self):
        original = copy.deepcopy(self.proofs)
        for key, value in [
            ("offset", 1),
            ("tokens_sha256", "0" * 64),
            ("source_id", "heldout"),
            ("demonstration_sources", ["heldout"]),
        ]:
            with self.subTest(key=key):
                self.proofs = copy.deepcopy(original)
                self.proofs["original-a"][key] = value
                with self.assertRaises(ValueError):
                    self.prepare()
        self.proofs = copy.deepcopy(original)
        del self.proofs["original-a"]
        with self.assertRaises(ValueError):
            self.prepare()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            proof_index([original["original-a"]] * 2)

    def test_approval_every_required_field_fails_before_discovery(self):
        approval = {
            "approved_by": "ARCH",
            "scope": "t028-occurrence-training",
            "manifest_sha256": "a" * 64,
            "launch_approved": True,
            "target_route_approved": True,
            "numerical_readiness_passed": True,
            "readiness_tokens": 12000,
            "arms": ["repeat-control"],
        }
        require_approval(approval, "a" * 64, "repeat-control")
        for key in approval:
            broken = dict(approval)
            del broken[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                require_approval(broken, "a" * 64, "repeat-control")
        run = subprocess.run(
            [
                sys.executable,
                "scripts/v13_occurrence_training.py",
                "--bundle",
                str(self.root / "absent"),
                "--manifest-sha",
                "a" * 64,
                "--workspace",
                str(self.root),
                "--arm",
                "repeat-control",
                "--output",
                str(self.root / "out"),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Exact T028 launch", run.stderr)
        self.assertNotIn("FileNotFoundError", run.stderr)
        self.assertFalse((self.root / "out").exists())

    def test_source_manifest_pin_and_closed_inventory_refuse(self):
        bundle = self.root / "bundle"
        bundle.mkdir()
        (bundle / "source.py").write_text("immutable")
        m = {
            "ticket": "T-028",
            "files": {"source.py": hashlib.sha256(b"immutable").hexdigest()},
            "references": {},
        }
        (bundle / "manifest.json").write_text(json.dumps(m))
        sha = hashlib.sha256((bundle / "manifest.json").read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, "manifest pin"):
            verify_local(bundle, "0" * 64, self.root)
        (bundle / "source.py").write_text("drift")
        with self.assertRaisesRegex(ValueError, "bundle file"):
            verify_local(bundle, sha, self.root)
        (bundle / "extra.py").touch()
        with self.assertRaisesRegex(ValueError, "inventory"):
            verify_local(bundle, sha, self.root)

    def test_configuration_changes_only_data_and_final_checkpoint_policy(self):
        parent = {
            "observer": {"checkpoints": [0, 307], "resume_allowed": False},
            "final_checkpoint_attempt": 307,
            "loss_reduction": "sequence_mean",
            "data": {"old": True},
            "runtime": {"unchanged": True},
        }
        before = copy.deepcopy(parent)
        config = configuration(
            parent, {"slots": 3069, "sources": 803, "target_tokens": 83274}, "a" * 64
        )
        self.assertEqual(parent, before)
        self.assertEqual(
            config["observer"], {"checkpoints": [0, 384], "resume_allowed": False}
        )
        self.assertEqual(
            config["selection"], "fixed final384 only, no early stopping or sweep"
        )
        self.assertEqual(config["loss_reduction"], "sequence_mean")
        self.assertEqual(config["runtime"], parent["runtime"])


if __name__ == "__main__":
    unittest.main()
