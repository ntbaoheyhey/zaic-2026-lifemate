import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_v208_public as legacy
from v20_g1_evaluate import sha
from v21_audio import score
from v208_public import fit_receipt, prepare_reference, require_reference


class AudioPublicTests(unittest.TestCase):
    def fixture(self, root, alpha=0.7):
        repo, spec_path, _, _, plan_path, quality_path = (
            legacy.G1PublicTests().fixture(root)
        )
        collected = spec_path.parent
        spec = json.loads(spec_path.read_text())
        spec["alpha"] = alpha
        spec_path.write_text(json.dumps(spec))
        plan = json.loads(plan_path.read_text())
        plan.update(
            authorization="USER-APPROVED v21",
            training=False,
            audio_only=True,
            evaluation_labels_uploaded=False,
            final_states_uploaded=False,
        )
        plan["files"]["spec.json"] = base64.b64encode(spec_path.read_bytes()).decode()
        plan_path.write_text(json.dumps(plan))
        path = collected / "input-provenance.json"
        provenance = json.loads(path.read_text())
        provenance.update(plan_sha256=sha(plan_path), spec_sha256=sha(spec_path))
        path.write_text(json.dumps(provenance))
        path = collected / "A152.run.json"
        run = json.loads(path.read_text())
        run.update(spec_sha256=sha(spec_path), fit_receipt=fit_receipt(spec))
        path.write_text(json.dumps(run))
        (collected / "H150.run.json").unlink()
        (collected / "collection.json").write_text(
            json.dumps({"job": plan["job"], "gpu_hours_actual": 0.8})
        )
        quality = json.loads(quality_path.read_text())
        quality["panels"].pop("H150")
        quality["panels"]["A152"].update(expected=152, score=34.4, timeouts=19)
        quality.update(alpha=alpha, spec_sha256=sha(spec_path))
        return repo, spec_path, plan_path, quality

    def test_audio_threshold_accepts_wise_alphas_without_text_or_timeout_gate(self):
        for alpha in (0.35, 0.5, 0.7, 1.0):
            with self.subTest(alpha=alpha), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                repo, spec, plan, quality = self.fixture(root, alpha)
                verdict = root / "verdict"
                with patch("v21_audio.measure_panels", return_value=quality) as call:
                    result = score(plan, spec.parent, root, root, verdict)
                self.assertEqual(call.call_args.args[-1], ("A152",))
                self.assertTrue(result["public_candidate"])
                reference = prepare_reference(
                    plan, spec.parent, verdict / "report.json", repo, root / "v21.json"
                )
                self.assertEqual(require_reference(reference, spec, repo)["alpha"], alpha)
                self.assertTrue(reference["s2_disaster_pending"])
                self.assertFalse(reference["promotion"])
                self.assertNotIn("details", reference["quality"]["panels"]["A152"])
                for key, value in (
                    ("score", 34.399),
                    ("score", float("nan")),
                    ("complete", False),
                    ("execution_errors", 1),
                ):
                    changed = copy.deepcopy(reference)
                    changed["quality"]["panels"]["A152"][key] = value
                    with self.assertRaises(ValueError):
                        require_reference(changed, spec, repo)
                with self.assertRaisesRegex(ValueError, "repeat|overwrite"):
                    score(plan, spec.parent, root, root, verdict)

    def test_changed_source_spec_or_provenance_cannot_reach_public(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            repo, spec, plan, quality = self.fixture(root)
            with patch("v21_audio.measure_panels", return_value=quality):
                score(plan, spec.parent, root, root, root / "verdict")
            report = root / "verdict/report.json"
            ref = prepare_reference(plan, spec.parent, report, repo, root / "v21.json")
            changed = copy.deepcopy(ref)
            changed["quality"]["alpha"] = 1.0
            with self.assertRaises(ValueError):
                require_reference(changed, spec, repo)
            (repo / "scripts/v20_g1_evaluate.py").write_text("# changed source")
            with self.assertRaisesRegex(ValueError, "changed"):
                require_reference(ref, spec, repo)
            p = spec.parent / "input-provenance.json"
            data = json.loads(p.read_text())
            data["evaluation_labels_uploaded"] = True
            p.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "frozen v21 plan"):
                score(plan, spec.parent, root, root, root / "new-verdict")
