import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_pipeline_release import prepare


class PipelineReleaseTests(unittest.TestCase):
    def test_rejects_unapproved_pipeline_and_checkpoint_drift_before_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            template = root / "template"
            template.mkdir()
            source = template / "source.py"
            source.write_text("pass\n")
            sha = hashlib.sha256(source.read_bytes()).hexdigest()
            original = {
                "best_id": "BEST",
                "config": {"timeout": 30},
                "files_sha256": {"source.py": sha},
                "requires_model_download": True,
            }
            (template / "package.json").write_text(json.dumps(original))
            sealed = {
                **original,
                "requires_model_download": False,
                "template_sha256": hashlib.sha256(
                    (template / "package.json").read_bytes()
                ).hexdigest(),
            }
            measured = root / "measured.json"
            measured.write_text(json.dumps(sealed))
            measured_hash = hashlib.sha256(measured.read_bytes()).hexdigest()
            request = {
                "id": "pipeline-03",
                "source_snapshot": str(template),
                "config": "BEST",
                "gate_passed": False,
                "package_sha256": measured_hash,
                "source_sha256": original["files_sha256"],
            }
            req = root / "request.json"
            run = root / "run.json"
            run.write_text(
                json.dumps(
                    {
                        "status": "complete",
                        "config": {"package_sha256": measured_hash},
                        "source_sha256": original["files_sha256"],
                    }
                )
            )
            output = root / "never-created"
            with patch(
                "prepare_pipeline_release.verify_package", return_value=original
            ):
                req.write_text(json.dumps(request))
                with self.assertRaisesRegex(ValueError, "authorization"):
                    prepare(req, measured, run, output)
                request["id"] = "pipeline-01"
                req.write_text(json.dumps(request))
                source.write_text("changed source\n")
                with self.assertRaisesRegex(ValueError, "bytes differ"):
                    prepare(req, measured, run, output)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
