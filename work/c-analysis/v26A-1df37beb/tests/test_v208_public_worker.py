import base64
import copy
import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from v208_g1_eval_worker import stage_asr
from v208_prepare_public import freeze_source, seal
from v208_public_worker import extract_input, run_commands, validate_plan


class PublicWorkerTests(unittest.TestCase):
    def test_freeze_restores_measured_code_after_training_source_advances(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            (repo / "scripts").mkdir(parents=True)
            for name in (
                "v208_public.py",
                "v208_public_worker.py",
                "v208_g1_eval_worker.py",
                "v20_score_g1.py",
                "v20_score_g0.py",
                "v2010_f1.py",
                "v2010_stable.py",
                "v2010_g3.py",
                "v2010_epoch.py",
                "v2010_g3_public.py",
                "v2010_i15.py",
                "v20_model_download.py",
            ):
                (repo / "scripts" / name).write_bytes(b"# new public helper\n")
            key = "scripts/v20_g1_evaluate.py"
            (repo / key).write_bytes(b"# later training revision\n")
            measured = b"# actual measured inference\n"
            helper = "scripts/v208_g1_eval_worker.py"
            measured_helper = b"# measured checkpoint staging helper\n"
            asr_config = b'{"model_type":"measured-asr"}'
            asr_pin = hashlib.sha256(asr_config).hexdigest()
            plan = root / "plan.json"
            plan.write_text(
                json.dumps(
                    {
                        "files": {
                            key: base64.b64encode(measured).decode(),
                            helper: base64.b64encode(measured_helper).decode(),
                            "asr/config.json": base64.b64encode(asr_config).decode(),
                            "spec.json": base64.b64encode(
                                json.dumps(
                                    {"asr_sha256": {"config.json": asr_pin}}
                                ).encode()
                            ).decode(),
                            "g1-evaluation/audio.jsonl": "NOT_SOURCE",
                        },
                        "pins": {
                            key: hashlib.sha256(measured).hexdigest(),
                            helper: hashlib.sha256(measured_helper).hexdigest(),
                            "asr/config.json": asr_pin,
                            "g1-evaluation/audio.jsonl": "ignored-data-pin",
                        },
                    }
                )
            )
            output = root / "snapshot"
            pins = freeze_source(plan, repo, output)
            self.assertEqual((output / key).read_bytes(), measured)
            self.assertNotEqual((repo / key).read_bytes(), measured)
            self.assertEqual((output / helper).read_bytes(), measured_helper)
            self.assertNotEqual((repo / helper).read_bytes(), measured_helper)
            self.assertEqual(len(pins), 14)
            self.assertEqual((output / "asr/config.json").read_bytes(), asr_config)
            self.assertFalse((output / "g1-evaluation").exists())
            with self.assertRaisesRegex(ValueError, "overwrite"):
                freeze_source(plan, repo, output)

    def plan(self):
        files = {
            name: b"{}"
            for name in ("spec.json", "reference.json", "scripts/v208_public.py")
        }
        return {
            "job": "synthetic-public-shard",
            "authorization": "USER-APPROVED v20.8",
            "training": False,
            "promotion": False,
            "mode": "public-audio",
            "hard_wall_seconds": 14400,
            "samples": 317,
            "index": 0,
            "files": {
                name: base64.b64encode(data).decode() for name, data in files.items()
            },
            "pins": {
                name: hashlib.sha256(data).hexdigest() for name, data in files.items()
            },
        }

    def test_notebook_runs_only_the_exact_private_plan_and_worker_under_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = root / "job"
            worker = b"# synthetic worker\n"
            plan = self.plan()
            report = seal(plan, worker, job)
            working = root / "working"
            working.mkdir()
            notebook = json.loads((job / "kernel/notebook.ipynb").read_text())
            code = "".join(notebook["cells"][0]["source"])
            code = code.replace("/kaggle/input", str(job / "input")).replace(
                "/kaggle/working", str(working)
            )
            with patch("subprocess.Popen") as launch:
                launch.return_value.wait.return_value = 0
                exec(compile(code, "public-test-bootstrap", "exec"), {})  # noqa: S102 -- authored sealed fixture
                self.assertTrue(launch.call_args.kwargs["start_new_session"])
                self.assertLessEqual(
                    launch.return_value.wait.call_args.kwargs["timeout"], 14360
                )
            self.assertEqual(
                json.loads((working / "public-plan.json").read_text()), plan
            )
            self.assertEqual((working / "public-worker.py").read_bytes(), worker)
            self.assertEqual(report["estimate_hours"], 4)
            (job / "input/public-worker.py").write_bytes(b"changed worker")
            with patch("subprocess.Popen") as launch:
                with self.assertRaisesRegex(ValueError, "worker changed"):
                    exec(compile(code, "public-test-bootstrap", "exec"), {})  # noqa: S102 -- authored sealed fixture
                launch.assert_not_called()

    def test_training_data_mutation_and_over_budget_plans_are_rejected(self):
        for key, value in (
            ("training", True),
            ("hard_wall_seconds", 14401),
            ("index", 2),
            ("samples", 634),
        ):
            plan = self.plan()
            plan[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_plan(plan)
        plan = copy.deepcopy(self.plan())
        plan["files"]["messages.jsonl"] = base64.b64encode(b"training").decode()
        plan["pins"]["messages.jsonl"] = hashlib.sha256(b"training").hexdigest()
        with self.assertRaisesRegex(ValueError, "contains data"):
            validate_plan(plan)

    def paired_plan(self):
        plan = self.plan()
        reference = json.dumps(
            {"measurement_policy": "v22-public-measurement"}
        ).encode()
        plan["authorization"] = "USER-APPROVED v22-A"
        plan["files"]["reference.json"] = base64.b64encode(reference).decode()
        plan["pins"]["reference.json"] = hashlib.sha256(reference).hexdigest()
        plan["input_manifest_sha256"] = "first-input"
        other = copy.deepcopy(plan)
        other.update(index=1, input_manifest_sha256="second-input")
        plan["paired_shard"] = other
        return plan

    def test_paired_plan_rejects_mixed_stacks_and_overlapping_inputs(self):
        validate_plan(self.paired_plan())
        for key, value in (
            ("index", 0),
            ("input_manifest_sha256", "first-input"),
            ("packages", {"different": "runtime"}),
            ("hard_wall_seconds", 14399),
            ("training", True),
            ("paired_shard", {}),
        ):
            plan = self.paired_plan()
            plan["paired_shard"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_plan(plan)

    def test_both_gpu_processes_start_before_wait_and_logs_are_distinct(self):
        with tempfile.TemporaryDirectory() as tmp:
            events = []

            def launch(command, **kwargs):
                events.append(("launch", kwargs["env"]["CUDA_VISIBLE_DEVICES"]))
                process = Mock()
                process.wait.side_effect = lambda **unused: (
                    events.append(("wait",)) or 0
                )
                process.poll.return_value = 0
                return process

            with patch("subprocess.Popen", side_effect=launch):
                run_commands(
                    [
                        (i, ["fixture"], Path(tmp) / f"p{i}/public.log")
                        for i in range(2)
                    ],
                    time.monotonic() + 5,
                    {"HF_HUB_OFFLINE": "1"},
                )
            self.assertEqual(events[:2], [("launch", "0"), ("launch", "1")])
            self.assertEqual(len(list(Path(tmp).glob("p*/public.log"))), 2)

    def test_real_processes_receive_distinct_devices_and_deadline_cleans_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            commands = [
                (
                    i,
                    [
                        sys.executable,
                        "-c",
                        "import os; print(os.environ['CUDA_VISIBLE_DEVICES'])",
                    ],
                    root / f"p{i}.log",
                )
                for i in range(2)
            ]
            run_commands(commands, time.monotonic() + 5, {})
            self.assertEqual(
                [(root / f"p{i}.log").read_text().strip() for i in range(2)], ["0", "1"]
            )
            launched = []
            original = subprocess.Popen

            def launch(*args, **kwargs):
                process = original(*args, **kwargs)
                launched.append(process)
                return process

            with (
                patch("subprocess.Popen", side_effect=launch),
                self.assertRaises(subprocess.TimeoutExpired),
            ):
                run_commands(
                    [
                        (
                            i,
                            [sys.executable, "-c", "import time; time.sleep(30)"],
                            root / f"slow{i}.log",
                        )
                        for i in range(2)
                    ],
                    time.monotonic() + 0.05,
                    {},
                )
            self.assertEqual(len(launched), 2)
            self.assertTrue(all(p.poll() is not None for p in launched))

    def test_public_keeps_measured_asr_metadata_when_mount_has_original_config(self):
        plan = self.plan()
        config = b'{"model_type":"measured-asr"}'
        weight = b"immutable-mounted-weights"
        expected = {
            "config.json": hashlib.sha256(config).hexdigest(),
            "model.safetensors": hashlib.sha256(weight).hexdigest(),
        }
        for name, content in (
            ("spec.json", json.dumps({"asr_sha256": expected}).encode()),
            ("asr/config.json", config),
        ):
            plan["files"][name] = base64.b64encode(content).decode()
            plan["pins"][name] = hashlib.sha256(content).hexdigest()
        validate_plan(plan)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mount, stage = root / "mount", root / "stage"
            mount.mkdir()
            (stage / "asr").mkdir(parents=True)
            (mount / "config.json").write_bytes(b'{"model_type":"original-export"}')
            (mount / "model.safetensors").write_bytes(weight)
            for name, encoded in plan["files"].items():
                target = stage / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(base64.b64decode(encoded))
            staged = stage_asr(mount, stage / "asr", expected)
            self.assertEqual((staged / "config.json").read_bytes(), config)
            self.assertTrue((staged / "model.safetensors").is_symlink())
        for mutation in ("missing", "changed", "weights"):
            altered = copy.deepcopy(plan)
            if mutation == "missing":
                del altered["files"]["asr/config.json"]
                del altered["pins"]["asr/config.json"]
            else:
                name = (
                    "asr/config.json"
                    if mutation == "changed"
                    else "asr/model.safetensors"
                )
                altered["files"][name] = base64.b64encode(b"changed").decode()
                altered["pins"][name] = hashlib.sha256(b"changed").hexdigest()
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                validate_plan(altered)
        plan = self.plan()
        plan["files"]["spec.json"] = base64.b64encode(b"changed spec").decode()
        with self.assertRaisesRegex(ValueError, "changed"):
            validate_plan(plan)

    def test_archive_extracts_exact_files_and_rejects_escape_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def archive(name, members):
                path = root / name
                with tarfile.open(path, "w:gz") as stream:
                    for target, content in members:
                        info = tarfile.TarInfo(target)
                        info.size = len(content)
                        stream.addfile(info, io.BytesIO(content))
                return path

            valid = archive(
                "valid.tgz",
                [
                    ("manifest.json", b"{}"),
                    ("data/public_test/input.jsonl", b"fixture\n"),
                ],
            )
            extract_input(valid, root / "output")
            self.assertEqual(
                (root / "output/data/public_test/input.jsonl").read_bytes(),
                b"fixture\n",
            )
            for i, bad in enumerate(("../escape", "/absolute")):
                invalid = archive(
                    f"bad-{i}.tgz", [("manifest.json", b"{}"), (bad, b"bad")]
                )
                with self.assertRaisesRegex(ValueError, "Unsafe"):
                    extract_input(invalid, root / f"bad-output-{i}")
                self.assertFalse((root / f"bad-output-{i}").exists())
