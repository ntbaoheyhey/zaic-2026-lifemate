import base64
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v208_g1_eval_worker import evaluation_modes, validate_plan
from v208_public import (
    FALLBACK_POLICY,
    fit_receipt,
    require_public_fallback,
    require_reference,
)
from v2010_i15 import (
    require_diagnostic,
    selected_gold_ids,
    sha,
    stopped_guard_contract,
)


class StoppedSnapshotTests(unittest.TestCase):
    def fixture(self):
        ids = [str(i) for i in range(150)]
        spec = {
            "diagnostic": "I22-I18",
            "job": "v20-i18-seg01",
            "checkpoint_complete": False,
            "training_guard_status": "STOP",
            "training_continuation_eligible": False,
            "adapter_directory": "fit/adapter",
            "checkpoint_record": "fit/training.json",
            "alpha": 1.0,
            "inference_transform": "untied-merge-cache-i10",
            "controller": {"timeout": 30},
            "base_sha256": {"base": "a" * 64},
            "adapter_sha256": {"adapter_model.safetensors": "b" * 64},
        }
        spec["gold_reuse"] = {
            "source_job": spec["job"],
            "ids": ids[:20],
            "adapter_sha256": spec["adapter_sha256"],
            **dict.fromkeys(
                (
                    "predictions_sha256",
                    "traces_sha256",
                    "plan_sha256",
                    "run_sha256",
                    "guard_sha256",
                    "receipt_sha256",
                ),
                "c" * 64,
            ),
        }
        quality = {
            "diagnostic": "I22-I18",
            "status": "I22_PASS",
            "public_candidate": True,
            "g1_pass": False,
            "g3_recipe_eligible": False,
            "cap_pass": True,
            "pilot_support": {
                "pilot_status": "STOP",
                "training_sources": 240,
                "adapter_sha256": spec["adapter_sha256"],
                "reuse": spec["gold_reuse"],
                "h150_ids": ids,
            },
            "panels": {
                "H150": {"complete": True, "score": 60, "execution_errors": 0},
                "A152": {"complete": True, "score": 34.393463, "execution_errors": 0},
            },
        }
        plan = {
            "job": "v20-i22-heldout-01",
            "parent_job": spec["job"],
            "diagnostic": "I22-I18",
            "authorization": "USER-APPROVED v20.10",
            "training": False,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "panels": {"H150": 130, "A152": 152},
            "hard_wall_seconds": 9000,
            "files": {},
        }
        return ids, spec, quality, plan

    def test_exact_twenty_reuse_preserves_training_stop(self):
        ids, spec, quality, plan = self.fixture()
        self.assertEqual(selected_gold_ids(spec, ids), ids[20:])
        self.assertEqual(
            evaluation_modes(plan, spec), (("gold", "H150"), ("audio", "A152"))
        )
        require_diagnostic(quality, spec)
        for mutate in (
            lambda s: s.update(checkpoint_complete=True),
            lambda s: s.update(training_guard_status="CONTINUE"),
            lambda s: s.update(training_continuation_eligible=True),
            lambda s: s.update(job="v20-i13-lr-b-01"),
            lambda s: s["gold_reuse"].update(adapter_sha256={}),
            lambda s: s["gold_reuse"]["ids"].__setitem__(0, "1"),
            lambda s: s["gold_reuse"].pop("run_sha256"),
        ):
            changed = copy.deepcopy(spec)
            mutate(changed)
            with self.assertRaises(ValueError):
                selected_gold_ids(changed, ids)
        for field, value in (
            ("training", True),
            ("hard_wall_seconds", 9001),
            ("panels", {"H150": 150, "A152": 152}),
        ):
            with self.assertRaises(ValueError):
                validate_plan(plan | {field: value})
        with self.assertRaises(ValueError):
            evaluation_modes(plan, spec | {"diagnostic": "I15-I13"})

    def test_public_pass_never_reclassifies_training_or_weakens_full_quality(self):
        _, spec, quality, _ = self.fixture()
        for mutate in (
            lambda q: q.update(g1_pass=True),
            lambda q: q.update(g3_recipe_eligible=True),
            lambda q: q.update(cap_pass=False),
            lambda q: q["pilot_support"].update(pilot_status="CONTINUE"),
            lambda q: q["panels"]["H150"].update(score=59.99),
            lambda q: q["panels"]["A152"].update(score=34.39),
            lambda q: q["panels"]["A152"].update(execution_errors=1),
        ):
            changed = copy.deepcopy(quality)
            mutate(changed)
            with self.assertRaises(ValueError):
                require_diagnostic(changed, spec)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "spec.json"
            path.write_text(json.dumps(spec))
            quality.update(spec_sha256=sha(path), alpha=1.0)
            reference = {
                "diagnostic": "I22-I18",
                "quality": quality,
                "training": False,
                "promotion": False,
                "spec_sha256": sha(path),
                "fit_receipt": fit_receipt(spec),
            }
            with patch("v208_public.checked_source", return_value=spec):
                self.assertEqual(require_reference(reference, path, tmp), spec)
                reference.pop("diagnostic")
                with self.assertRaisesRegex(ValueError, "reclassified"):
                    require_reference(reference, path, tmp)

    def test_worker_bootstrap_validates_without_the_project_installed(self):
        _, _, _, plan = self.fixture()
        worker = Path(__file__).resolve().parents[1] / "scripts/v208_g1_eval_worker.py"
        code = (
            "import json,runpy,sys; module=runpy.run_path(sys.argv[1]); "
            "module['validate_plan'](json.loads(sys.argv[2]))"
        )
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, "-I", "-S", "-c", code, str(worker), json.dumps(plan)],
                cwd=tmp,
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_user_fallback_preserves_failed_verdict_and_requires_explicit_policy(self):
        _, spec, quality, _ = self.fixture()
        quality.update(status="I22_FAIL", public_candidate=False)
        quality["panels"]["H150"]["score"] = 58.514286
        original = copy.deepcopy(quality)
        require_public_fallback(quality, spec)
        self.assertEqual(quality, original)
        with self.assertRaises(ValueError):
            require_diagnostic(quality, spec)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "spec.json"
            path.write_text(json.dumps(spec))
            quality.update(spec_sha256=sha(path), alpha=1.0)
            reference = {
                "diagnostic": "I22-I18",
                "quality": quality,
                "training": False,
                "promotion": False,
                "spec_sha256": sha(path),
                "fit_receipt": fit_receipt(spec),
                "fallback_public": FALLBACK_POLICY,
                "s2_disaster_pending": True,
                "g1_pass": False,
                "g3_recipe_eligible": False,
            }
            with patch("v208_public.checked_source", return_value=spec):
                self.assertEqual(require_reference(reference, path, tmp), spec)
                for field, value in (
                    ("fallback_public", "unknown"),
                    ("s2_disaster_pending", False),
                    ("g1_pass", True),
                    ("g3_recipe_eligible", True),
                    ("training", True),
                    ("promotion", True),
                ):
                    with self.assertRaises(ValueError):
                        require_reference(reference | {field: value}, path, tmp)
                reference.pop("fallback_public")
                with self.assertRaises(ValueError):
                    require_reference(reference, path, tmp)

    def test_fallback_does_not_relax_audio_errors_or_training_stop(self):
        _, spec, quality, _ = self.fixture()
        quality.update(status="I22_FAIL", public_candidate=False)
        quality["panels"]["H150"]["score"] = 50
        require_public_fallback(quality, spec)
        for mutate in (
            lambda q: q["panels"]["H150"].update(score=49.99),
            lambda q: q["panels"]["H150"].update(score=60),
            lambda q: q["panels"]["H150"].update(score=float("nan")),
            lambda q: q["panels"]["A152"].update(score=34.39),
            lambda q: q["panels"]["A152"].update(execution_errors=1),
            lambda q: q["panels"]["H150"].update(complete=False),
            lambda q: q.update(status="I22_PASS", public_candidate=True),
            lambda q: q.update(g3_recipe_eligible=True),
            lambda q: q.update(cap_pass=False),
        ):
            changed = copy.deepcopy(quality)
            mutate(changed)
            with self.assertRaises(ValueError):
                require_public_fallback(changed, spec)
        with self.assertRaises(ValueError):
            require_public_fallback(
                quality, spec | {"training_guard_status": "CONTINUE"}
            )

    def test_stopped_contract_binds_inputs_checkpoint_and_actual_guard(self):
        ids, spec, _, _ = self.fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old, guard, bundle = [root / name for name in ("old", "guard", "bundle")]

            def write(path, value):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(value))

            rows = [{"id": sid, "audio_text": "visible"} for sid in ids]
            evaluation = {
                "panels": {"h20": ids[:20]},
                "initial_state_hashes": dict.fromkeys(ids[:20], "state"),
            }
            files = {
                "bundle/config.json": json.dumps({"controller": spec["controller"]}),
                "bundle/evaluation/config.json": json.dumps(evaluation),
                "bundle/evaluation/data/train/train.jsonl": "\n".join(
                    map(json.dumps, rows[:20])
                ),
            }
            plan = {
                "job": spec["job"],
                "files": {
                    k: base64.b64encode(v.encode()).decode() for k, v in files.items()
                },
                "pins": {
                    k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()
                },
            }
            parent = root / "parent.json"
            write(parent, plan)
            write(
                old / "input-provenance.json",
                {
                    "plan_sha256": sha(parent),
                    "file_pins": plan["pins"],
                    "base_pins": spec["base_sha256"],
                },
            )
            write(old / "fit/training.json", {"adapter_sha256": spec["adapter_sha256"]})
            write(old / "fit/resume-receipt.json", {})
            for name in ("h20.jsonl", "h20.traces.jsonl"):
                path = old / "probe" / name
                path.parent.mkdir(exist_ok=True)
                path.write_text(
                    "".join(json.dumps({"id": sid}) + "\n" for sid in ids[:20])
                )
            write(old / "probe/h20.run.json", {"status": "complete"})
            write(
                old / "collection.json",
                {
                    "cap_pass": True,
                    "files_sha256": {
                        str(p.relative_to(old)): sha(p)
                        for p in old.rglob("*")
                        if p.is_file()
                    },
                },
            )
            write(guard / "h20.json", {"complete": True})
            boundary = {
                "job": spec["job"],
                "arm": "I18",
                "guard_status": "STOP",
                "epoch_complete": False,
                "continuation_eligible": False,
                "g1_pass": False,
                "sources_seen": 240,
                "probe_scope": "clean_heldout",
                "plan_sha256": sha(parent),
                "quality_sha256": sha(guard / "h20.json"),
                "receipt_sha256": sha(old / "fit/resume-receipt.json"),
            }
            write(guard / "report.json", boundary)
            write(
                bundle / "manifest.json",
                {
                    "panels": {"H150": ids},
                    "initial_state_hashes": dict.fromkeys(ids, "state"),
                },
            )
            (bundle / "gold.jsonl").write_text("\n".join(map(json.dumps, rows)))
            reuse = stopped_guard_contract(parent, old, guard, bundle, spec)
            self.assertEqual(
                selected_gold_ids(spec | {"gold_reuse": reuse}, ids), ids[20:]
            )
            write(guard / "report.json", boundary | {"guard_status": "CONTINUE"})
            with self.assertRaisesRegex(ValueError, "stopped checkpoint"):
                stopped_guard_contract(parent, old, guard, bundle, spec)
            write(guard / "report.json", boundary)
            rows[0]["audio_text"] = "different"
            (bundle / "gold.jsonl").write_text("\n".join(map(json.dumps, rows)))
            with self.assertRaisesRegex(ValueError, "visible inputs"):
                stopped_guard_contract(parent, old, guard, bundle, spec)
