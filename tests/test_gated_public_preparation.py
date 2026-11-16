import contextlib
import copy
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_cuda_llm_handoff
import test_kaggle_public_gate as fixtures
import test_retrieval_public_gate as retrieval_fixtures

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import prepare_kaggle_submission


class GatedPublicPreparationTests(unittest.TestCase):
    def test_requested_main_keeps_best_and_restores_private_weights_in_four_layouts(
        self,
    ):
        self.prepare_case(trial=True, main=True)

    def test_candidate_requires_authorization_and_exact_measured_snapshot(self):
        current = {"id": "original-best"}
        candidate = {"id": "requested-main"}
        deployment = {"best_snapshot": candidate}
        for requested, auth in [
            (None, None),
            (candidate, None),
            (current, {"user_approved": True}),
        ]:
            with (
                self.subTest(requested=requested, auth=auth),
                self.assertRaises(ValueError),
            ):
                prepare_kaggle_submission.select_snapshot(
                    deployment, current, requested, auth
                )
        self.assertEqual(
            prepare_kaggle_submission.select_snapshot(
                deployment, current, candidate, {"user_approved": True}
            ),
            candidate,
        )
        self.assertEqual(current, {"id": "original-best"})

    def test_private_shard_and_exact_setup_pass_four_layouts_without_models(self):
        self.prepare_case(trial=False)

    def test_authorized_trial_packages_full634_without_rewriting_failed_gate(self):
        self.prepare_case(trial=True)

    def test_retained_retrieval_packages_exact_arm_and_passes_four_layouts(self):
        self.prepare_case(trial=False, retrieval=True)

    def prepare_case(self, trial, main=False, retrieval=False):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gate = root / "gate"
            gate.mkdir()
            if retrieval:
                args = retrieval_fixtures.fixture(gate)
            elif trial:
                args, auth = fixtures.PublicGateTests().trial_fixture(gate)
            else:
                args = fixtures.PublicGateTests().fixture(gate)
            notebook, deployment, run, report, package = args
            (gate / "payload").mkdir()
            package.rename(gate / "payload/package")
            package = gate / "payload/package"
            (gate / "kernel").mkdir()
            notebook.rename(gate / "kernel/notebook.ipynb")
            (gate / "results").mkdir()
            (gate / "results/b1-fla.run.json").write_text(json.dumps(run))
            best = {"id": "synthetic-gate"}
            deployment["best_snapshot"] = best
            external_inputs = []
            if main:
                with contextlib.chdir(root):
                    tuned, model_package, _ = (
                        test_cuda_llm_handoff.CudaLlmHandoffTests().fixture()
                    )
                best["llm"] = tuned["llm"]
                meta = json.loads((package / "package.json").read_text())
                for key in (
                    "model_key",
                    "model_directory",
                    "model",
                    "asr",
                    "merged_checkpoints",
                ):
                    meta[key] = model_package[key]
                external_asr = root / "external-asr/merged-asr"
                external_asr.mkdir(parents=True)
                weight = external_asr / "weights.safetensors"
                weight.write_bytes(b"synthetic-asr")
                weight_hash = hashlib.sha256(weight.read_bytes()).hexdigest()
                meta["files_sha256"]["models/asr/weights.safetensors"] = weight_hash
                deployment["external_weights"] = {
                    "package/models/asr/weights.safetensors": {
                        "source_suffix": "merged-asr/weights.safetensors",
                        "sha256": weight_hash,
                    }
                }
                (package / "package.json").write_text(json.dumps(meta))
                from stage_kaggle_llm import staged_manifest

                projected = staged_manifest(meta)
                template_hash = hashlib.sha256(
                    (
                        json.dumps(projected, ensure_ascii=False, indent=2) + "\n"
                    ).encode()
                ).hexdigest()
                deployment["frozen_package_sha256"] = report["template_sha256"] = (
                    template_hash
                )
                run["source_sha256"] = copy.deepcopy(projected["files_sha256"])
                report["gate_run_fingerprint"] = hashlib.sha256(
                    json.dumps(run, sort_keys=True).encode()
                ).hexdigest()
                auth["reference_fingerprint"] = report["gate_run_fingerprint"]
                (gate / "results/b1-fla.run.json").write_text(json.dumps(run))
                (gate / "kernel/kernel-metadata.json").write_text(
                    json.dumps(
                        {
                            "is_private": True,
                            "kernel_sources": [
                                "private-owner/asr",
                                "private-owner/main",
                            ],
                        }
                    )
                )
                external_inputs = [root / "external-asr", root / "models/llm"]
            (gate / "run.json").write_text(json.dumps(deployment))
            (gate / "payload/dev-a-input").mkdir()
            (gate / "payload/dev-a-input/bundle.json").write_text("{}")
            (gate / "payload/setup").mkdir()
            (gate / "payload/setup/materialize_cuda_package.py").write_text(
                "# synthetic\n"
            )
            (root / "outputs").mkdir()
            actual_best = {"id": "original-best"} if main else best
            if retrieval:
                actual_best = {
                    **best,
                    "id": "synthetic-retained",
                    "retrieval": {
                        "arm": retrieval_fixtures.ARM,
                        "reference_job": deployment["id"],
                        "gate_run_fingerprint": report["gate_run_fingerprint"],
                    },
                }
                retrieval_score = retrieval_fixtures.write_results(
                    gate, deployment, run, report
                )
            (root / "outputs/BEST.json").write_text(json.dumps(actual_best))
            handoff = root / "cuda.json"
            handoff.write_text(json.dumps({"runs": [report]}))
            (root / "scripts").mkdir()
            for name in (
                "kaggle_submission_job.py",
                "kaggle_public_gate.py",
                "kaggle_public_shards.py",
                "retrieval_public_gate.py",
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
            if trial:
                reference = root / "reference.json"
                reference.write_text(json.dumps(report))
                auth["reference_report"] = str(reference)
                request = root / "request.json"
                request.write_text(json.dumps({"trial_authorization": auth}))
                argv = argv[:-3] + ["--trial-request", str(request), "--full-public"]
            if main:
                candidate = root / "candidate.json"
                candidate.write_text(json.dumps(best))
                argv += ["--candidate-snapshot", str(candidate)]
                for external in external_inputs:
                    argv += ["--external-input", str(external)]
            if retrieval:
                argv += [
                    "--retrieval-score",
                    str(retrieval_score),
                    "--retrieval-arm",
                    retrieval_fixtures.ARM,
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
            self.assertEqual(
                json.loads((root / "outputs/BEST.json").read_text()), actual_best
            )
            self.assertFalse(plan["promotes_best"])
            if main:
                self.assertEqual(
                    metadata["kernel_sources"],
                    ["private-owner/asr", "private-owner/main"],
                )
                self.assertEqual(plan["candidate_snapshot"], best)
            self.assertEqual(record["preflight_layouts"], 4)
            self.assertEqual(plan["selection"]["samples"], 634 if trial else 317)
            self.assertEqual(plan["smoke_samples"], 5)
            self.assertEqual(plan["smoke_only"], not trial)
            self.assertEqual(plan["quality_gate_passed"], not trial)
            if trial:
                self.assertEqual(plan["trial_authorization"], auth)
                self.assertEqual(plan["selection"]["count"], 1)
                self.assertFalse(
                    json.loads((output / "payload/gate-report.json").read_text())[
                        "gate"
                    ]["passed"]
                )
            self.assertEqual(
                (output / "payload/package/package.json").read_bytes(),
                (package / "package.json").read_bytes(),
            )
            self.assertEqual(
                plan["backend"]["entrypoint"],
                "scripts/retrieval_submission_entrypoint.py"
                if retrieval
                else "scripts/cuda_cached.py",
            )
            if retrieval:
                self.assertEqual(
                    plan["backend"]["retrieval_arm"], retrieval_fixtures.ARM
                )
                self.assertTrue(
                    (output / "payload/setup/retrieval_public_gate.py").is_file()
                )
