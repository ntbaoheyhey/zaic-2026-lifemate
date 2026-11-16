import base64
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v208_g1_eval_worker import evaluation_modes, validate_plan
from v2010_epoch_reuse import contract, score, selected_gold_ids, sha


class EpochReuseTests(unittest.TestCase):
    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    def jsonl(self, path, values):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(value) + "\n" for value in values))

    def receipt(self, folder):
        self.write(
            folder / "collection.json",
            {
                "cap_pass": True,
                "files_sha256": {
                    str(p.relative_to(folder)): sha(p)
                    for p in folder.rglob("*")
                    if p.is_file() and p.name != "collection.json"
                },
            },
        )

    def fixture(self, root):
        ids = [str(i) for i in range(150)]
        old, guard, bundle = (root / n for n in ("old", "guard", "bundle"))
        rows = [{"id": sid, "audio_text": "visible"} for sid in ids]
        ec = {
            "panels": {"h20": ids[:20]},
            "initial_state_hashes": dict.fromkeys(ids[:20], "state"),
        }
        files = {
            "bundle/config.json": json.dumps({"controller": {"timeout": 30}}),
            "bundle/evaluation/config.json": json.dumps(ec),
            "bundle/evaluation/data/train/train.jsonl": "\n".join(
                map(json.dumps, rows[:20])
            ),
        }
        plan = {
            "job": "fit",
            "files": {
                k: base64.b64encode(v.encode()).decode() for k, v in files.items()
            },
            "pins": {
                k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()
            },
        }
        parent = root / "parent.json"
        self.write(parent, plan)
        spec = {
            "job": "fit",
            "checkpoint_complete": True,
            "adapter_directory": "fit/adapter",
            "checkpoint_record": "fit/training.json",
            "alpha": 1.0,
            "inference_transform": "untied-merge-cache-i10",
            "controller": {"timeout": 30},
            "base_sha256": {"base": "base-pin"},
            "adapter_sha256": {
                "adapter_config.json": "a" * 64,
                "adapter_model.safetensors": "b" * 64,
            },
        }
        self.write(
            old / "input-provenance.json",
            {
                "job": "fit",
                "plan_sha256": sha(parent),
                "file_pins": plan["pins"],
                "base_pins": spec["base_sha256"],
            },
        )
        spec["training_provenance_sha256"] = sha(old / "input-provenance.json")
        self.write(
            old / "fit/training.json", {"adapter_sha256": spec["adapter_sha256"]}
        )
        self.write(old / "fit/resume-receipt.json", {})
        for name in ("h20.jsonl", "h20.traces.jsonl"):
            self.jsonl(old / "probe" / name, [{"id": sid} for sid in ids[:20]])
        self.write(old / "probe/h20.run.json", {"status": "complete"})
        self.receipt(old)
        self.write(guard / "h20.json", {"complete": True})
        self.write(
            guard / "report.json",
            {
                "guard_status": "CONTINUE",
                "epoch_complete": True,
                "probe_scope": "clean_heldout",
                "plan_sha256": sha(parent),
                "quality_sha256": sha(guard / "h20.json"),
                "receipt_sha256": sha(old / "fit/resume-receipt.json"),
            },
        )
        self.write(
            bundle / "manifest.json",
            {
                "panels": {"H150": ids},
                "initial_state_hashes": dict.fromkeys(ids, "state"),
            },
        )
        self.jsonl(bundle / "gold.jsonl", rows)
        spec["evaluation_manifest_sha256"] = sha(bundle / "manifest.json")
        return ids, parent, old, guard, bundle, spec

    def test_reuse_contract_selects_only_unmeasured_ids_and_rejects_changed_context(
        self,
    ):
        with tempfile.TemporaryDirectory() as tmp:
            ids, parent, old, guard, bundle, spec = self.fixture(Path(tmp))
            spec["epoch_guard_reuse"] = contract(parent, old, guard, bundle, spec)
            self.assertEqual(selected_gold_ids(spec, ids), ids[20:])
            self.jsonl(
                bundle / "gold.jsonl",
                [{"id": sid, "audio_text": "changed"} for sid in ids],
            )
            with self.assertRaisesRegex(ValueError, "visible inputs"):
                contract(parent, old, guard, bundle, spec)

    def test_changed_checkpoint_duplicate_ids_and_failed_guard_cannot_reuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            ids, parent, old, guard, bundle, spec = self.fixture(Path(tmp))
            spec["epoch_guard_reuse"] = contract(parent, old, guard, bundle, spec)
            for mutate in (
                lambda s: s.update(alpha=0.5),
                lambda s: s.update(checkpoint_complete=False),
                lambda s: s.update(adapter_sha256={}),
                lambda s: s["epoch_guard_reuse"]["ids"].__setitem__(0, "1"),
            ):
                changed = copy.deepcopy(spec)
                mutate(changed)
                with self.assertRaises(ValueError):
                    selected_gold_ids(changed, ids)
            boundary = json.loads((guard / "report.json").read_text())
            boundary["guard_status"] = "STOP"
            self.write(guard / "report.json", boundary)
            with self.assertRaisesRegex(ValueError, "Guard checkpoint"):
                contract(parent, old, guard, bundle, spec)

    def test_worker_cannot_repeat_twenty_or_claim_reuse_without_contract(self):
        plan = {
            "epoch_guard_reuse": True,
            "authorization": "USER-APPROVED v20.10",
            "training": False,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "panels": {"H150": 130, "A152": 152},
            "hard_wall_seconds": 7200,
            "files": {},
        }
        self.assertEqual(
            evaluation_modes(plan, {"epoch_guard_reuse": {}}),
            (("gold", "H150"), ("audio", "A152")),
        )
        with self.assertRaises(ValueError):
            evaluation_modes(plan, {})
        plan["panels"]["H150"] = 150
        with self.assertRaises(ValueError):
            validate_plan(plan)

    def test_full_local_gate_uses_twenty_retained_plus_130_new_and_keeps_partial_failure(
        self,
    ):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ids, parent, old, guard, bundle, spec = self.fixture(root)
            spec["epoch_guard_reuse"] = contract(parent, old, guard, bundle, spec)
            new = root / "new"
            spec_path = new / "g1-spec.json"
            self.write(spec_path, spec)
            receipt = hashlib.sha256(
                json.dumps(spec, sort_keys=True).encode()
            ).hexdigest()
            self.write(
                new / "H150.run.json",
                {
                    "samples": 130,
                    "spec_sha256": sha(spec_path),
                    "fit_receipt": receipt,
                },
            )
            self.jsonl(root / "train/train.jsonl", [{"id": sid} for sid in ids])
            audio = {"complete": True, "score": 35, "execution_errors": 0}

            def metric(panel, expected, *_args):
                self.assertEqual(expected, ids)
                self.assertTrue(set(ids[:20]) <= set(panel["predictions"]))
                return {
                    "complete": panel["complete"],
                    "score": 60,
                    "execution_errors": 0,
                }

            for count in (130, 129):
                self.jsonl(
                    new / "H150.jsonl", [{"id": sid} for sid in ids[20 : 20 + count]]
                )
                self.jsonl(
                    new / "H150.traces.jsonl",
                    [
                        {"id": sid, "fit_receipt": receipt}
                        for sid in ids[20 : 20 + count]
                    ],
                )
                self.receipt(new)
                with (
                    patch(
                        "v20_score_g1.measure_panels",
                        return_value={"panels": {"A152": audio}},
                    ),
                    patch("v20_score_g0.rollout_metric", side_effect=metric),
                    patch("lifemate.data.tools_from_catalog", return_value={}),
                    patch("lifemate.data.load_runtime", return_value=None),
                ):
                    result = score(new, old, bundle, root, spec_path, root / str(count))
                self.assertEqual(
                    result["status"], "PASS" if count == 130 else "INCOMPLETE"
                )
            (old / "probe/h20.traces.jsonl").write_text("changed")
            with self.assertRaisesRegex(ValueError, "collection changed"):
                score(new, old, bundle, root, spec_path, root / "tampered")
