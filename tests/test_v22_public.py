import base64
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from v22_asr_task_eval import PairedASRSample
from v22_public import assemble, reference
from v208_public import V22_POLICY, require_reference, run, sha
from v208_public_worker import validate_plan


class V22PublicTests(unittest.TestCase):
    def fixture(self, root, *, soup=False):
        repo = Path(__file__).resolve().parents[1]
        spec = root / "spec.json"
        spec.write_text(
            json.dumps(
                {
                    "controller": {},
                    "alpha": 1.0,
                    "inference_transform": "untied-merge-cache-i10",
                    "asr_sha256": {"config.json": "fixture"},
                }
            )
        )
        if soup:
            value = json.loads(spec.read_text())
            value.update(job="first", base_sha256={"config.json": "base-pin"})
            value["soup"] = {
                "method": "uniform-merged-weights",
                "coefficients": [0.5, 0.5],
                "second": {**value, "job": "second"},
            }
            spec.write_text(json.dumps(value))
        plan = root / "plan.json"
        plan.write_text(
            json.dumps(
                {
                    "pins": {"scripts/v20_g1_evaluate.py": "fixture"},
                    "model": {},
                    "packages": {},
                    "template_sha256": "template",
                }
            )
        )
        path = root / "reference.json"
        ref = reference(plan, spec, repo, path, "ASR2", "qwen")
        return repo, spec, path, ref

    def test_public_needs_no_dev_score_but_keeps_checkpoint_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            repo, spec, _, ref = self.fixture(Path(directory))
            self.assertNotIn("quality", ref)
            self.assertEqual(require_reference(ref, spec, repo)["alpha"], 1)
            ref["quality"] = {"score": 0, "empty": 634, "timeouts": 634}
            require_reference(ref, spec, repo)
            for field, value in (
                ("training", True),
                ("watchdog_seconds", 30),
                ("batch_all_sample_clips", False),
                ("spec_sha256", "changed"),
            ):
                changed = {**ref, field: value}
                with self.subTest(field=field), self.assertRaises(ValueError):
                    require_reference(changed, spec, repo)

    def test_runtime_uses_batched_asr_and_fifty_second_controller_and_watchdog(self):
        self.check_public_runtime(soup=False)

    def test_soup_runtime_checks_both_checkpoints_and_requires_second_mount(self):
        self.check_public_runtime(soup=True)

    def check_public_runtime(self, *, soup):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo, spec, ref_path, _ = self.fixture(root, soup=soup)
            bundle = root / "bundle"
            data = bundle / "data/public_test/public_test.jsonl"
            data.parent.mkdir(parents=True)
            rows = [{"id": f"fixture_{i}"} for i in range(317)]
            data.write_text("".join(json.dumps(row) + "\n" for row in rows))
            ids = [r["id"] for r in rows]
            (bundle / "manifest.json").write_text(
                json.dumps(
                    {
                        "reference_sha256": sha(ref_path),
                        "spec_sha256": sha(spec),
                        "training_eligible": False,
                        "index": 0,
                        "count": 2,
                        "samples": 317,
                        "files_sha256": {},
                        "initial_state_hashes": dict.fromkeys(ids, "fixture"),
                        "selection_sha256": hashlib.sha256(
                            "\n".join(ids).encode()
                        ).hexdigest(),
                    }
                )
            )
            output = root / "public.jsonl"
            with (
                patch("v208_public.verify_files"),
                patch("v208_public.verify_fit_checkpoint") as verify,
                patch("v21_offline_guard.install"),
                patch("v208_public.HardWatchdog") as watchdog,
                patch("v208_public.run_guarded_samples"),
            ):
                watchdog.return_value.load_seconds = [0]
                arguments = (
                    bundle, ref_path, spec, repo, root / "training",
                    root / "base", root / "asr", output,
                )
                # A missing soup mount or an unexpected second mount must not
                # silently turn the requested measurement into a single model.
                with self.assertRaises(ValueError):
                    run(*arguments, soup_training=None if soup else root / "second")
                watchdog.assert_not_called()
                if soup:
                    verify.side_effect = [None, ValueError("Changed second checkpoint")]
                    with self.assertRaisesRegex(ValueError, "Changed second"):
                        run(*arguments, soup_training=root / "second")
                    watchdog.assert_not_called()
                    verify.side_effect = None
                verify.reset_mock()
                run(
                    *arguments,
                    soup_training=root / "second" if soup else None,
                )
            factory, settings = watchdog.call_args.args
            self.assertIs(factory, PairedASRSample)
            self.assertEqual(settings["config"]["timeout"], 50)
            self.assertEqual(settings["asr_kind"], "qwen")
            self.assertEqual(watchdog.call_args.kwargs["seconds"], 50)
            self.assertTrue(watchdog.call_args.kwargs["measurement_budget"])
            self.assertEqual(verify.call_count, 2 if soup else 1)
            if soup:
                self.assertEqual(settings["soup_training"], str(root / "second"))
                self.assertEqual(verify.call_args.args[2]["job"], "second")
            else:
                self.assertNotIn("soup_training", settings)
            metadata = json.loads(output.with_suffix(".run.json").read_text())
            self.assertEqual(metadata["measurement_policy"], V22_POLICY)
            self.assertTrue(metadata["batch_all_sample_clips"])

    def test_worker_cannot_mislabel_legacy_authorization_as_v22(self):
        files = {
            "spec.json": b"{}",
            "scripts/v208_public.py": b"# fixture\n",
            "reference.json": json.dumps({"measurement_policy": V22_POLICY}).encode(),
        }
        plan = {
            "authorization": "USER-APPROVED v22-A",
            "training": False,
            "promotion": False,
            "mode": "public-audio",
            "hard_wall_seconds": 14400,
            "samples": 317,
            "index": 0,
            "files": {k: base64.b64encode(v).decode() for k, v in files.items()},
            "pins": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
        }
        validate_plan(plan)
        plan["authorization"] = "USER-APPROVED v21"
        with self.assertRaises(ValueError):
            validate_plan(plan)

    def shards(self, root):
        ids = [f"fixture_{i}" for i in range(634)]
        folders = [root / "p0", root / "p1"]
        for index, folder in enumerate(folders):
            folder.mkdir()
            metadata = {
                "status": "complete",
                "samples": 317,
                "index": index,
                "count": 2,
                "measurement_policy": V22_POLICY,
                "watchdog_seconds": 50,
                "controller_seconds": 50,
                "batch_all_sample_clips": True,
                "reference_sha256": "reference",
                "spec_sha256": "spec",
                "source_sha256": {},
                "fit_receipt": "fit",
                "asr_name": "ASR2",
                "asr_kind": "qwen",
            }
            (folder / "public.run.json").write_text(json.dumps(metadata))
            selected = ids[index * 317 : (index + 1) * 317]
            rows = [
                {"id": sid, "tool_calls": [], "state_hash": "fixture"}
                for sid in selected
            ]
            traces = [
                {"id": sid, "executed_call_count": 0, "timed_out": True}
                for sid in selected
            ]
            for name, values in (
                ("public.jsonl", rows),
                ("public.traces.jsonl", traces),
            ):
                (folder / name).write_text(
                    "".join(json.dumps(r) + "\n" for r in values)
                )
        return ids, folders

    def test_kit_pass_releases_all_empty_timeout_file_and_mismatch_never_reaches_kit(
        self,
    ):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ids, folders = self.shards(root)

            def convert(source, target, _):
                target.write_bytes(source.read_bytes())
                return {"status": "PASS", "do_nothing_fills": 0}

            with (
                patch("v22_public.public_inputs", return_value=(ids, {}, {})),
                patch("make_submission.make_submission", side_effect=convert),
                patch("v22_public.subprocess.run") as kit,
            ):
                kit.return_value = SimpleNamespace(
                    returncode=0, stdout="PASS", stderr=""
                )
                result = assemble(root, folders, root / "result.jsonl")
                self.assertEqual((result["empty"], result["timeouts"]), (634, 634))
                self.assertEqual(result["status"], "READY_FOR_USER_UPLOAD")
                self.assertIn("zaic_tools", kit.call_args.args[0])
                self.assertIn("--validate", kit.call_args.args[0])
                path = folders[1] / "public.run.json"
                original = json.loads(path.read_text())
                for field, value in (
                    ("spec_sha256", "other"),
                    ("asr_name", "other"),
                    ("watchdog_seconds", 30),
                ):
                    changed = copy.deepcopy(original)
                    changed[field] = value
                    path.write_text(json.dumps(changed))
                    kit.reset_mock()
                    with self.subTest(field=field), self.assertRaises(ValueError):
                        assemble(root, folders, root / "invalid.jsonl")
                    kit.assert_not_called()
                path.write_text(json.dumps(original))
                kit.return_value.returncode = 1
                with self.assertRaisesRegex(ValueError, "Kit validation failed"):
                    assemble(root, folders, root / "invalid.jsonl")
                self.assertFalse((root / "invalid.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
