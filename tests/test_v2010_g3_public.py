import base64
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_v208_public_worker as worker_fixtures
import test_v2010_g3 as warm_fixtures
from v208_prepare_public import prepare as prepare_shard
from v208_public import require_reference
from v208_public_worker import validate_plan
from v2010_g3 import digest
from v2010_g3_public import prepare, require_final, require_shard_budget
from v2010_score import boundary
from v2010_stable import fingerprint, sha, source_order


class FinalPublicTests(unittest.TestCase):
    @staticmethod
    def write(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data) + "\n")

    def fixture(self, root):
        cfg, rows, messages = warm_fixtures.WarmStartTests().fixture()
        cfg["hard_wall_seconds"] = 6000
        source_spec = cfg["g1_support"]["spec"]
        source_spec.update(
            base_sha256={"base": "base-pin"},
            asr_sha256={"asr": "asr-pin"},
            asr_manifest_sha256="asr-manifest",
        )
        cfg["g1_support"]["spec_digest"] = digest(source_spec)
        files = {
            "bundle/config.json": json.dumps(cfg).encode(),
            "bundle/messages.jsonl": messages,
            "scripts/v20_g1_evaluate.py": b"# measured inference fixture\n",
        }
        source = root / "scripts/v20_g1_evaluate.py"
        source.parent.mkdir()
        source.write_bytes(files["scripts/v20_g1_evaluate.py"])
        plan = {
            "job": "g3",
            "phase": "G3",
            "hard_wall_seconds": 6000,
            "model": cfg["model"],
            "packages": {},
            "template_sha256": "template",
            "continuation": {
                "next_position": {"epoch": 0, "cursor": 800},
                "sources_seen": 800,
                "charged_seconds": 35000,
            },
            "files": {k: base64.b64encode(v).decode() for k, v in files.items()},
            "pins": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
        }
        plan_path = root / "plan.json"
        self.write(plan_path, plan)
        count = len(rows)
        state = {
            "fingerprint": fingerprint(cfg),
            "epoch": 0,
            "cursor": count,
            "sources_seen": count,
            "loss_guard_stop": False,
        }
        adapter = {
            "adapter_config.json": "c" * 64,
            "adapter_model.safetensors": "d" * 64,
        }
        training = {
            "source_config": cfg,
            "guard": state,
            "epoch": 1,
            "complete": True,
            "sources": count,
            "next_position": {"epoch": 1, "cursor": 0},
            "segment_sources": count - 800,
            "skipped_steps": 2,
            "adapter_sha256": adapter,
        }
        steps = [
            {"source": cfg["source_ids"][i], "position": p, "epoch": 1}
            for p, i in enumerate(source_order(count, 0)[800:], 800)
        ]
        probe = {
            "complete": True,
            "expected": 20,
            "score": 30,
            "timeouts": 4,
            "execution_errors": 0,
        }
        collection = {"job": "g3", "gpu_hours_actual": 1.0, "cap_pass": True}
        wall = {"hard_budget_seconds": 6000, "elapsed_seconds": 3500}
        collected, guard = root / "collected", root / "guard"
        self.write(
            collected / "input-provenance.json",
            {
                "job": "g3",
                "plan_sha256": sha(plan_path),
                "file_pins": plan["pins"],
                "base_pins": source_spec["base_sha256"],
            },
        )
        self.write(collected / "fit/training.json", training)
        self.write(collected / "wall-result.json", wall)
        (collected / "fit/steps.jsonl").write_text(
            "".join(json.dumps(s) + "\n" for s in steps)
        )
        receipt = {
            "fingerprint": fingerprint(cfg),
            "next_position": training["next_position"],
            "files_sha256": {
                "training.json": sha(collected / "fit/training.json"),
                **{"adapter/" + k: v for k, v in adapter.items()},
            },
        }
        self.write(collected / "fit/resume-receipt.json", receipt)
        self.write(guard / "h20.json", probe)
        report = boundary(plan, cfg, training, steps, probe, collection, wall)
        report.update(
            plan_sha256=sha(plan_path),
            quality_sha256=sha(guard / "h20.json"),
            receipt_sha256=sha(collected / "fit/resume-receipt.json"),
        )
        self.write(guard / "report.json", report)
        collection["files_sha256"] = {
            str(p.relative_to(collected)): sha(p)
            for p in collected.rglob("*")
            if p.is_file()
        }
        self.write(collected / "collection.json", collection)
        output = root / "public-reference"
        prepare(plan_path, collected, guard, root, output)
        return (
            output,
            json.loads((output / "reference.json").read_text()),
            json.loads((output / "spec.json").read_text()),
        )

    def test_final_receipt_reaches_public_with_only_source_arm_clean_scores(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output, reference, spec = self.fixture(root)
            self.assertEqual(
                require_reference(reference, output / "spec.json", root), spec
            )
            self.assertNotIn("panels", reference["quality"])
            self.assertFalse(reference["quality"]["g1_pass"])
            self.assertFalse(reference["promotion"])
            self.assertEqual(reference["public_shard_caps_seconds"], [2000, 2000])
            self.assertNotIn('"messages":', (output / "reference.json").read_text())
            with self.assertRaisesRegex(ValueError, "overwrite"):
                prepare(
                    root / "plan.json", root / "collected", root / "guard", root, output
                )

    def test_failed_source_partial_final_or_budget_cannot_become_eligible(self):
        with tempfile.TemporaryDirectory() as temporary:
            _, reference, spec = self.fixture(Path(temporary))
            changes = [
                lambda r: r["g3_support"]["config"]["g1_support"]["quality"]["panels"][
                    "H150"
                ].update(score=59.9),
                lambda r: r["g3_support"]["checkpoint"].update(complete=False),
                lambda r: r["g3_support"]["checkpoint"].update(epoch=2),
                lambda r: r["g3_support"]["checkpoint"]["guard"].update(
                    loss_guard_stop=True
                ),
                lambda r: r["g3_support"]["probe"].update(timeouts=5),
                lambda r: r["g3_support"]["collection"].update(gpu_hours_actual=2),
                lambda r: r.update(public_shard_caps_seconds=[2500, 2500]),
                lambda r: r["quality"].update(g1_pass=True),
            ]
            for change in changes:
                candidate = copy.deepcopy(reference)
                change(candidate)
                with self.subTest(change=change), self.assertRaises(ValueError):
                    require_final(candidate, spec)
            changed_spec = copy.deepcopy(spec)
            changed_spec["adapter_sha256"]["adapter_model.safetensors"] = "other"
            with self.assertRaises(ValueError):
                require_final(reference, changed_spec)

    def test_reserved_shard_cap_is_checked_before_input_and_inside_bootstrap(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output, reference, _ = self.fixture(root)
            require_shard_budget(reference, 0, 2000)
            with patch("v208_prepare_public.prepare_input") as read_input:
                with self.assertRaisesRegex(ValueError, "reserved G3 budget"):
                    prepare_shard(
                        root / "no-public",
                        output / "reference.json",
                        output / "spec.json",
                        root,
                        root / "job",
                        0,
                        cap=2001,
                    )
                read_input.assert_not_called()
            plan = worker_fixtures.PublicWorkerTests().plan()
            payload = json.dumps(reference).encode()
            plan["files"]["reference.json"] = base64.b64encode(payload).decode()
            plan["pins"]["reference.json"] = hashlib.sha256(payload).hexdigest()
            plan["hard_wall_seconds"] = 2000
            validate_plan(plan)
            plan["hard_wall_seconds"] = 2001
            with self.assertRaisesRegex(ValueError, "reserved G3 budget"):
                validate_plan(plan)

    def test_changed_collected_record_is_rejected_before_reference_creation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.fixture(root)
            record = root / "collected/fit/training.json"
            record.write_text(record.read_text() + " ")
            with self.assertRaisesRegex(ValueError, "collection changed"):
                prepare(
                    root / "plan.json",
                    root / "collected",
                    root / "guard",
                    root,
                    root / "changed",
                )
            self.assertFalse((root / "changed").exists())
