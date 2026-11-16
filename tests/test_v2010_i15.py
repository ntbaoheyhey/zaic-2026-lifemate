import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v20_score_g0 import collect_panel
from v208_g1_eval_worker import evaluation_modes, validate_plan
from v208_public import fit_receipt, require_reference
from v2010_i15 import DIAGNOSTIC, PARENT, require_diagnostic, selected_gold_ids


class RetainedPilotTests(unittest.TestCase):
    def fixture(self):
        ids = [str(i) for i in range(150)]
        spec = {
            "diagnostic": DIAGNOSTIC,
            "job": PARENT,
            "checkpoint_complete": False,
            "adapter_directory": "fit/adapter",
            "checkpoint_record": "fit/training.json",
            "alpha": 1.0,
            "inference_transform": "untied-merge-cache-i10",
            "adapter_sha256": {"adapter_model.safetensors": "a" * 64},
            "gold_reuse": {
                "source_job": PARENT,
                "ids": ids[:50],
                "predictions_sha256": "b" * 64,
                "traces_sha256": "c" * 64,
                "plan_sha256": "d" * 64,
            },
        }
        quality = {
            "diagnostic": DIAGNOSTIC,
            "status": "I15_PASS",
            "public_candidate": True,
            "g1_pass": False,
            "g3_recipe_eligible": False,
            "cap_pass": True,
            "pilot_support": {
                "pilot_status": "INCOMPLETE",
                "training_sources": 1546,
                "adapter_sha256": spec["adapter_sha256"],
                "reuse": spec["gold_reuse"],
                "h150_ids": ids,
            },
            "panels": {
                "H150": {"complete": True, "score": 60, "execution_errors": 0},
                "A152": {"complete": True, "score": 34.393463, "execution_errors": 0},
            },
        }
        return ids, spec, quality

    def test_only_the_hundred_unmeasured_gold_rows_are_selected(self):
        ids, spec, quality = self.fixture()
        self.assertEqual(selected_gold_ids(spec, ids), ids[50:])
        require_diagnostic(quality, spec)
        for change in (
            lambda s: s["gold_reuse"]["ids"].__setitem__(0, "1"),
            lambda s: s["gold_reuse"]["ids"].__setitem__(0, "foreign"),
            lambda s: s.update(checkpoint_complete=True),
            lambda s: s.update(job="another-checkpoint"),
            lambda s: s.update(alpha=0.5),
        ):
            candidate = copy.deepcopy(spec)
            change(candidate)
            with self.assertRaises(ValueError):
                selected_gold_ids(candidate, ids)

    def test_full_quality_cannot_turn_the_incomplete_training_pilot_into_g3(self):
        _, spec, quality = self.fixture()
        for change in (
            lambda q: q.update(g1_pass=True),
            lambda q: q.update(g3_recipe_eligible=True),
            lambda q: q.update(cap_pass=False),
            lambda q: q["panels"]["H150"].update(score=59.9),
            lambda q: q["panels"]["A152"].update(execution_errors=1),
            lambda q: q["panels"]["A152"].update(complete=False),
            lambda q: q["pilot_support"].update(adapter_sha256={}),
        ):
            candidate = copy.deepcopy(quality)
            change(candidate)
            with self.assertRaises(ValueError):
                require_diagnostic(candidate, spec)

    def test_worker_keeps_the_registered_counts_and_matches_spec_purpose(self):
        _, spec, _ = self.fixture()
        plan = {
            "diagnostic": DIAGNOSTIC,
            "parent_job": PARENT,
            "authorization": "USER-APPROVED v20.10",
            "training": False,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "panels": {"H150": 100, "A152": 152},
            "hard_wall_seconds": 10800,
            "files": {},
        }
        self.assertEqual(
            evaluation_modes(plan, spec), (("gold", "H150"), ("audio", "A152"))
        )
        with self.assertRaises(ValueError):
            evaluation_modes(plan, {})
        changed = copy.deepcopy(plan)
        changed["panels"]["H150"] = 150
        with self.assertRaises(ValueError):
            validate_plan(changed)
        changed = copy.deepcopy(plan)
        changed["hard_wall_seconds"] = 10801
        with self.assertRaises(ValueError):
            validate_plan(changed)

    def test_public_binding_preserves_both_panels_and_diagnostic_purpose(self):
        import hashlib

        _, spec, quality = self.fixture()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "spec.json"
            path.write_text(json.dumps(spec))
            pin = hashlib.sha256(path.read_bytes()).hexdigest()
            quality.update(spec_sha256=pin, alpha=1.0)
            reference = {
                "diagnostic": DIAGNOSTIC,
                "quality": quality,
                "training": False,
                "promotion": False,
                "spec_sha256": pin,
                "fit_receipt": fit_receipt(spec),
            }
            with patch("v208_public.checked_source", return_value=spec):
                self.assertEqual(require_reference(reference, path, temporary), spec)
                reference.pop("diagnostic")
                with self.assertRaisesRegex(ValueError, "reclassified"):
                    require_reference(reference, path, temporary)

    def test_union_keeps_every_original_prediction_and_rejects_duplicate_inference(
        self,
    ):
        ids, _, _ = self.fixture()
        with tempfile.TemporaryDirectory() as temporary:
            paths = [Path(temporary) / name for name in ("old.jsonl", "new.jsonl")]
            for path, selected in zip(paths, (ids[:50], ids[50:]), strict=True):
                content = "".join(json.dumps({"id": sid}) + "\n" for sid in selected)
                path.write_text(content)
                path.with_suffix(".traces.jsonl").write_text(content)
            original = paths[0].read_bytes()
            panel = collect_panel(paths, ids)
            self.assertTrue(panel["complete"])
            self.assertEqual(paths[0].read_bytes(), original)
            with paths[1].open("a") as stream:
                stream.write(json.dumps({"id": ids[0]}) + "\n")
            with self.assertRaisesRegex(ValueError, "duplicate"):
                collect_panel(paths, ids)
