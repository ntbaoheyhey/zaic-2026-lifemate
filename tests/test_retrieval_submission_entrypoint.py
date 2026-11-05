import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import retrieval_submission_entrypoint as deploy
from cuda_release_entrypoint import retrieval_arguments
from kaggle_submission_job import inference_command
from paired_retrieval_audio import SharedFactory
from submission_runtime import HardWatchdog
from test_submission_runtime import SyntheticSample


class TaggedSample(SyntheticSample):
    def __call__(self, row, publish):
        result = super().__call__(row, publish)
        result["trace"]["retrieval_arm"] = row["_retrieval_arm"]
        return result


class RetrievalSubmissionTests(unittest.TestCase):
    def test_public_runner_forwards_only_the_packaged_retrieval_arm(self):
        backend = {
            "entrypoint": "scripts/retrieval_submission_entrypoint.py",
            "cuda_attention": "memory-efficient",
            "cuda_dtype": "float16",
            "retrieval_arm": "main-anchor",
        }
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            with patch.object(
                deploy.entry,
                "verify_package",
                return_value={"retrieval_arms": ["main-e5", "main-anchor"]},
            ):
                command = inference_command(package, backend)
                self.assertEqual(command[-2:], ["--retrieval-arm", "main-anchor"])
                self.assertEqual(command[command.index("--cuda-dtype") + 1], "float16")
                for change in (
                    {"retrieval_arm": None},
                    {"retrieval_arm": "main-quota"},
                    {"entrypoint": "scripts/cuda_exact_cache.py"},
                ):
                    with self.subTest(change=change), self.assertRaises(ValueError):
                        inference_command(package, {**backend, **change})

    def test_policy_must_be_declared_in_immutable_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            for arms in ([], ["main-e5"], ["main-e5", "main-bm25"]):
                with (
                    self.subTest(arms=arms),
                    patch.object(
                        deploy.entry,
                        "verify_package",
                        return_value={"retrieval_arms": arms},
                    ),
                    self.assertRaises(ValueError),
                ):
                    deploy.selected_policy(package, "main-anchor")
            with patch.object(
                deploy.entry,
                "verify_package",
                return_value={"retrieval_arms": ["main-e5", "main-anchor"]},
            ):
                self.assertIsNone(deploy.selected_policy(package, "main-anchor"))

    def test_quota_uses_only_the_packaged_heldout_calibration(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            policy = package / "configs/retrieval-policy.json"
            policy.parent.mkdir()
            policy.write_text(json.dumps({"partition": "train-heldout"}))
            meta = {
                "retrieval_arms": ["main-e5", "main-quota"],
                "files_sha256": {
                    "configs/retrieval-policy.json": deploy.digest(policy)
                },
            }
            with patch.object(deploy.entry, "verify_package", return_value=meta):
                self.assertEqual(
                    deploy.selected_policy(package, "main-quota"), str(policy.resolve())
                )
                policy.write_text(json.dumps({"partition": "dev-A"}))
                with self.assertRaisesRegex(ValueError, "differs"):
                    deploy.selected_policy(package, "main-quota")
                meta["files_sha256"]["configs/retrieval-policy.json"] = deploy.digest(
                    policy
                )
                with self.assertRaisesRegex(ValueError, "train-heldout"):
                    deploy.selected_policy(package, "main-quota")

    def test_single_arm_matches_paired_worker_and_restores_entrypoint(self):
        factory = lambda handler, settings: HardWatchdog(
            TaggedSample, settings, startup=10
        )
        settings = {"model": "same-frozen-model", "config": {"timeout": 30}}
        created, results = [], []

        def shared(arms, calibration):
            value = SharedFactory(arms, calibration, factory=factory)
            created.append(value)
            return value

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paired = shared(["main-anchor"], None)
            paired.arm = "main-anchor"
            worker = paired(TaggedSample, settings)
            expected = worker.run({"id": "sample"}, root / "paired")
            paired.close()

            argv = [
                "single",
                "--retrieval-arm",
                "main-anchor",
                "--package",
                tmp,
                "--output",
                "out.jsonl",
            ]
            prior = deploy.entry.HardWatchdog, deploy.entry.CudaAudioSample

            def entry():
                self.assertEqual(
                    sys.argv, ["single", "--package", tmp, "--output", "out.jsonl"]
                )
                self.assertIs(deploy.entry.CudaAudioSample, deploy.RetrievalSample)
                handle = deploy.entry.HardWatchdog(
                    deploy.entry.CudaAudioSample, settings
                )
                results.append(handle.run({"id": "sample"}, root / "single"))

            with (
                patch.object(sys, "argv", argv),
                patch.object(deploy, "selected_policy", return_value=None),
                patch.object(deploy, "SharedFactory", side_effect=shared),
                patch.object(deploy.entry, "main", side_effect=entry),
            ):
                deploy.main()
                self.assertIs(sys.argv, argv)
                self.assertEqual(
                    (deploy.entry.HardWatchdog, deploy.entry.CudaAudioSample), prior
                )
            self.assertEqual(results[0]["prediction"], expected["prediction"])
            self.assertEqual(results[0]["trace"]["retrieval_arm"], "main-anchor")
            self.assertEqual(len(results[0]["prediction"]["tool_calls"]), 1)
            self.assertIsNone(created[-1].worker.process)

    def test_inference_exception_restores_global_factory_and_arguments(self):
        argv = ["single", "--retrieval-arm", "main-anchor", "--package", "pkg"]
        prior = deploy.entry.HardWatchdog, deploy.entry.CudaAudioSample
        with (
            patch.object(sys, "argv", argv),
            patch.object(deploy, "selected_policy", return_value=None),
            patch.object(
                deploy.entry, "main", side_effect=RuntimeError("test failure")
            ),
            self.assertRaisesRegex(RuntimeError, "test failure"),
        ):
            deploy.main()
        self.assertEqual(
            (deploy.entry.HardWatchdog, deploy.entry.CudaAudioSample), prior
        )

    def test_release_requires_an_explicit_frozen_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text(
                json.dumps({"retrieval_arms": ["main-e5", "main-anchor"]})
            )
            backend = {
                "entrypoint": "scripts/retrieval_submission_entrypoint.py",
                "retrieval_arm": "main-anchor",
            }
            self.assertEqual(
                retrieval_arguments(backend, root), ["--retrieval-arm", "main-anchor"]
            )
            for changed in (
                {"entrypoint": backend["entrypoint"]},
                {**backend, "retrieval_arm": "main-quota"},
                {**backend, "entrypoint": "scripts/cuda_exact_cache.py"},
            ):
                with self.subTest(backend=changed), self.assertRaises(ValueError):
                    retrieval_arguments(changed, root)
            self.assertEqual(
                retrieval_arguments(
                    {"entrypoint": "scripts/cuda_exact_cache.py"}, root
                ),
                [],
            )

    def test_mmr_and_reverse_pass_through_public_and_release_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            for arm in ("main-mmr-quota", "main-bm25-reverse"):
                meta = {"retrieval_arms": ["main-e5", arm]}
                (package / "package.json").write_text(json.dumps(meta))
                backend = {
                    "entrypoint": "scripts/retrieval_submission_entrypoint.py",
                    "cuda_attention": "memory-efficient",
                    "cuda_dtype": "float16",
                    "retrieval_arm": arm,
                }
                with (
                    self.subTest(arm=arm),
                    patch.object(deploy.entry, "verify_package", return_value=meta),
                ):
                    self.assertIsNone(deploy.selected_policy(package, arm))
                    expected = ["--retrieval-arm", arm]
                    self.assertEqual(retrieval_arguments(backend, package), expected)
                    self.assertEqual(inference_command(package, backend)[-2:], expected)
                    missing = {
                        **backend,
                        "retrieval_arm": (
                            "main-bm25-reverse"
                            if arm == "main-mmr-quota"
                            else "main-mmr-quota"
                        ),
                    }
                    with self.assertRaises(ValueError):
                        retrieval_arguments(missing, package)
                    with self.assertRaises(ValueError):
                        inference_command(package, missing)


if __name__ == "__main__":
    unittest.main()
