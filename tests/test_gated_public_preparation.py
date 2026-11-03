import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_kaggle_public_gate as fixtures

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import prepare_kaggle_submission


class GatedPublicPreparationTests(unittest.TestCase):
    def test_private_shard_and_exact_setup_pass_four_layouts_without_models(self):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gate = root / "gate"
            gate.mkdir()
            notebook, deployment, run, report, package = (
                fixtures.PublicGateTests().fixture(gate)
            )
            (gate / "payload").mkdir()
            package.rename(gate / "payload/package")
            package = gate / "payload/package"
            (gate / "kernel").mkdir()
            notebook.rename(gate / "kernel/notebook.ipynb")
            (gate / "results").mkdir()
            (gate / "results/b1-fla.run.json").write_text(json.dumps(run))
            best = {"id": "synthetic-gate"}
            deployment["best_snapshot"] = best
            (gate / "run.json").write_text(json.dumps(deployment))
            (gate / "payload/dev-a-input").mkdir()
            (gate / "payload/dev-a-input/bundle.json").write_text("{}")
            (gate / "payload/setup").mkdir()
            (gate / "payload/setup/materialize_cuda_package.py").write_text(
                "# synthetic\n"
            )
            (root / "outputs").mkdir()
            (root / "outputs/BEST.json").write_text(json.dumps(best))
            handoff = root / "cuda.json"
            handoff.write_text(json.dumps({"runs": [report]}))
            (root / "scripts").mkdir()
            for name in (
                "kaggle_submission_job.py",
                "kaggle_public_gate.py",
                "kaggle_public_shards.py",
            ):
                shutil.copy2(repo / "scripts" / name, root / "scripts" / name)
            data = root / "data/public_test"
            (data / "audio").mkdir(parents=True)
            (data / "audio/common.wav").write_bytes(b"synthetic")
            (data / "zaic_tools").mkdir()
            (data / "zaic_tools/__init__.py").write_text("# synthetic\n")
            (data / "public_test_tools_catalog.json").write_text('{"apps":[]}')
            (data / "sample_submission.jsonl").write_text("{}\n")
            rows = []
            for index in range(634):
                sid = f"synthetic-{index}"
                rows.append({"id": sid, "audio": "audio/common.wav", "history": []})
                env = data / "public_test_environment" / sid
                env.mkdir(parents=True)
                (env / "state.json").write_text('{"opaque":true}')
            (data / "public_test.jsonl").write_text(
                "".join(json.dumps(r) + "\n" for r in rows)
            )
            argv = [
                "prepare",
                "--job-id",
                "synthetic-public",
                "--owner",
                "synthetic-owner",
                "--root",
                str(root / "data"),
                "--gate-job",
                str(gate),
                "--cuda-handoff",
                str(handoff),
                "--shard-index",
                "1",
                "--smoke-only",
            ]
            original_path = sys.path[:]
            try:
                with (
                    contextlib.chdir(root),
                    patch.object(sys, "argv", argv),
                    patch(
                        "prepare_kaggle_submission.subprocess.check_output",
                        return_value="synthetic-commit",
                    ),
                    patch(
                        "prepare_kaggle_submission.verify_bundle", return_value=({}, [])
                    ),
                    patch("cuda_latency.verify_bundle", return_value=({}, [])),
                    patch("prepare_kaggle_submission.verify_package", return_value={}),
                    patch(
                        "submission_entrypoint.verify_package",
                        return_value=json.loads((package / "package.json").read_text()),
                    ),
                    contextlib.redirect_stdout(io.StringIO()),
                ):
                    prepare_kaggle_submission.main()
            finally:
                sys.path[:] = original_path
            output = root / "outputs/kaggle/synthetic-public"
            metadata = json.loads((output / "kernel/kernel-metadata.json").read_text())
            record = json.loads((output / "run.json").read_text())
            plan = json.loads((output / "payload/public-plan.json").read_text())
            self.assertTrue(metadata["is_private"])
            self.assertEqual(record["preflight_layouts"], 4)
            self.assertEqual(plan["selection"]["samples"], 317)
            self.assertEqual(plan["smoke_samples"], 5)
            self.assertTrue(plan["smoke_only"])
            self.assertEqual(
                (output / "payload/package/package.json").read_bytes(),
                (package / "package.json").read_bytes(),
            )
            self.assertEqual(plan["backend"]["entrypoint"], "scripts/cuda_cached.py")
