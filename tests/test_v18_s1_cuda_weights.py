"""Candidate provenance must fail closed before the private S1 scorer starts."""

import json
import tempfile
import unittest
from pathlib import Path

from v18_s1_cuda_weights import verified_plan
from v18_s1_score import digest


class CandidateProvenanceTests(unittest.TestCase):
    def test_rejects_tampered_weights_revision_and_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            main = root / "main"
            main.mkdir()
            (main / "run.json").write_text(
                json.dumps({"base_model": "frozen", "base_revision": "revision"})
            )
            base = root / "base"
            base.mkdir()
            weight = base / "model.safetensors"
            weight.write_bytes(b"pinned tensor file")
            plan = {
                "evaluation_only": True,
                "variant": "a050",
                "main_export_sha256": digest(main / "run.json"),
                "base_model": "frozen",
                "base_revision": "revision",
                "sources": {
                    "base": {
                        "path": str(base),
                        "files_sha256": {weight.name: digest(weight)},
                    }
                },
            }
            path = root / "plan.json"
            for variant in ("a035", "a050", "a070"):
                path.write_text(json.dumps({**plan, "variant": variant}))
                self.assertEqual(verified_plan(path, main)["variant"], variant)
            for key, value in (
                ("base_revision", "different"),
                ("evaluation_only", False),
                ("variant", "unapproved"),
                ("variant", "soup"),
            ):
                with self.subTest(key=key, value=value):
                    path.write_text(json.dumps({**plan, key: value}))
                    with self.assertRaises(ValueError):
                        verified_plan(path, main)
            path.write_text(json.dumps(plan))
            weight.write_bytes(b"replaced tensor file")
            with self.assertRaises(ValueError):
                verified_plan(path, main)
