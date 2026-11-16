import base64
import copy
import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v20_g1_evaluate import verify_files
from v208_g1_eval_worker import (
    evaluation_modes,
    locate_training,
    sha,
    stage_asr,
    stage_files,
    validate_plan,
)
from v208_prepare_g1_eval import seal


class HeldoutWorkerTests(unittest.TestCase):
    def test_v21_audio_uses_each_registered_alpha_without_reusing_gold(self):
        plan = self.plan()
        plan.update(
            authorization="USER-APPROVED v21",
            audio_only=True,
            parent_job="v20-i18-seg01",
            panels={"A152": 152},
            hard_wall_seconds=5400,
        )
        spec = {
            "job": plan["parent_job"],
            "inference_transform": "untied-merge-cache-i10",
        }
        for alpha in (0.35, 0.5, 0.7, 1.0):
            self.assertEqual(
                evaluation_modes(plan, {**spec, "alpha": alpha}),
                (("audio", "A152"),),
            )
        for key, value in (
            ("training", True),
            ("evaluation_labels_uploaded", True),
            ("final_states_uploaded", True),
            ("panels", {"A152": 20}),
            ("hard_wall_seconds", 5401),
            ("diagnostic", "I22-I18"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                evaluation_modes({**plan, key: value}, {**spec, "alpha": 0.7})
        for key, value in (
            ("job", "different-checkpoint"),
            ("alpha", 0.8),
            ("inference_transform", "unmerged"),
            ("gold_reuse", {"ids": ["old"]}),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                evaluation_modes(plan, {**spec, "alpha": 0.7, key: value})

    def test_f1_audio_mode_does_not_repeat_gold_or_accept_another_checkpoint(self):
        plan = self.plan()
        plan.update(
            audio_only=True,
            authorization="USER-APPROVED v20.10",
            parent_job="v20-f1-b-01",
            panels={"A152": 152},
        )
        spec = {
            "job": "v20-f1-b-01",
            "adapter_directory": "epoch-006/fit/adapter",
            "checkpoint_record": "epoch-006/fit/training.json",
            "alpha": 1.0,
            "inference_transform": "untied-merge-cache-i10",
        }
        self.assertEqual(evaluation_modes(plan, spec), (("audio", "A152"),))
        for key, value in (
            ("alpha", 0.5),
            ("inference_transform", "unmerged"),
            ("adapter_directory", "epoch-005/fit/adapter"),
        ):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "epoch6"):
                evaluation_modes(plan, {**spec, key: value})
        for key, value in (
            ("parent_job", "other"),
            ("authorization", "USER-APPROVED v20.8"),
            ("audio_only", 1),
            ("panels", {"H150": 150, "A152": 152}),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_plan({**plan, key: value})
        self.assertEqual(
            evaluation_modes(self.plan(), {}), (("gold", "H150"), ("audio", "A152"))
        )

    def plan(self):
        data = b"visible input"
        return {
            "job": "g1-eval-test",
            "parent_job": "g1-test",
            "authorization": "USER-APPROVED v20.8",
            "training": False,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "panels": {"H150": 150, "A152": 152},
            "hard_wall_seconds": 10800,
            "files": {"bundle/visible.json": base64.b64encode(data).decode()},
            "pins": {"bundle/visible.json": hashlib.sha256(data).hexdigest()},
        }

    def fixture(self, root):
        source = root / "source"
        adapter = source / "fit/epoch-001"
        adapter.mkdir(parents=True)
        (source / "input-provenance.json").write_text('{"job":"g1-test"}')
        (adapter / "adapter_config.json").write_text("{}")
        (adapter / "adapter_model.safetensors").write_bytes(b"tiny test bytes")
        pins = {
            name: sha(adapter / name)
            for name in ("adapter_config.json", "adapter_model.safetensors")
        }
        record = adapter / "progress.json"
        record.write_text(json.dumps({"epoch": 1, "adapter_sha256": pins}))
        return source, {
            "training_provenance_sha256": sha(source / "input-provenance.json"),
            "checkpoint_record": "fit/epoch-001/progress.json",
            "checkpoint_record_sha256": sha(record),
            "adapter_directory": "fit/epoch-001",
            "adapter_sha256": pins,
        }

    def test_remote_receipt_cannot_substitute_another_adapter(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, spec = self.fixture(root)
            self.assertEqual(locate_training(root, spec), source.resolve())
            weight = source / "fit/epoch-001/adapter_model.safetensors"
            weight.write_bytes(b"other checkpoint")
            with self.assertRaisesRegex(ValueError, "hash-pinned"):
                locate_training(root, spec)
            changed = copy.deepcopy(spec)
            changed["adapter_sha256"]["adapter_model.safetensors"] = sha(weight)
            # Changing the weight pin alone cannot invalidate the training receipt.
            with self.assertRaisesRegex(ValueError, "hash-pinned"):
                locate_training(root, changed)

    def test_duplicate_sources_and_path_escape_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, spec = self.fixture(root)
            shutil.copytree(source, root / "duplicate")
            with self.assertRaisesRegex(ValueError, "one complete"):
                locate_training(root, spec)
            spec["adapter_directory"] = "../outside"
            with self.assertRaisesRegex(ValueError, "escapes"):
                locate_training(root, spec)

    def flatten(self, root):
        source, spec = self.fixture(root)
        flat = root / "input/flat"
        flat.mkdir(parents=True)
        for path in source.rglob("*"):
            if path.is_file():
                shutil.copyfile(path, flat / path.name)
        return flat, spec

    def test_flat_dataset_reconstructs_exact_tree_without_external_links(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            flat, spec = self.flatten(root)
            with self.assertRaisesRegex(ValueError, "one complete"):
                locate_training(root / "input", spec)
            target = locate_training(
                root / "input", spec, flat_destination=root / "stage"
            )
            self.assertEqual(target, (root / "stage").resolve())
            verify_files(target / spec["adapter_directory"], spec["adapter_sha256"])
            self.assertEqual(
                sha(target / spec["checkpoint_record"]),
                spec["checkpoint_record_sha256"],
            )
            for path in target.rglob("*"):
                if path.is_file():
                    self.assertFalse(path.is_symlink())
                    self.assertEqual(path.read_bytes(), (flat / path.name).read_bytes())
            with self.assertRaises(FileExistsError):
                locate_training(root / "input", spec, flat_destination=target)

    def test_flat_recovery_rejects_corruption_and_duplicate_mounts_before_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            flat, spec = self.flatten(root)
            shutil.copytree(flat, flat.parent / "duplicate")
            with self.assertRaisesRegex(ValueError, "one complete"):
                locate_training(root / "input", spec, flat_destination=root / "stage")
            self.assertFalse((root / "stage").exists())
            weight = flat / "adapter_model.safetensors"
            weight.write_bytes(b"different checkpoint")
            (flat.parent / "duplicate/adapter_model.safetensors").write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "one complete"):
                locate_training(root / "input", spec, flat_destination=root / "stage")
            self.assertFalse((root / "stage").exists())

    def test_flat_recovery_preserves_input_and_containment_guards(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            flat, spec = self.flatten(root)
            with self.assertRaisesRegex(ValueError, "immutable inputs"):
                locate_training(root / "input", spec, flat_destination=flat / "stage")
            for key in ("checkpoint_record", "adapter_directory"):
                changed = dict(spec, **{key: "../outside"})
                with self.assertRaisesRegex(ValueError, "escapes"):
                    locate_training(
                        root / "input", changed, flat_destination=root / "stage"
                    )
            with (
                patch(
                    "v208_g1_eval_worker.shutil.copyfile",
                    lambda src, dst: Path(dst).write_bytes(b"changed"),
                ),
                self.assertRaisesRegex(ValueError, "changed during"),
            ):
                locate_training(root / "input", spec, flat_destination=root / "stage")

    def test_asr_links_only_matching_tensors_and_rechecks_existing_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "input"
            source.mkdir()
            weight = source / "model.safetensors"
            weight.write_bytes(b"ASR2 fixture")
            pins = {weight.name: sha(weight)}
            target = stage_asr(source, root / "stage", pins) / weight.name
            self.assertTrue(target.is_symlink())
            self.assertEqual(target.resolve(), weight.resolve())
            verify_files(target.parent, pins, linked_root=source)
            # Default model/adapter verification still forbids external links.
            with self.assertRaisesRegex(ValueError, "changed"):
                verify_files(target.parent, pins)
            with self.assertRaisesRegex(ValueError, "changed"):
                verify_files(target.parent, pins, linked_root=root / "unrelated")
            with self.assertRaisesRegex(ValueError, "escapes"):
                verify_files(
                    target.parent,
                    {"../input/model.safetensors": sha(weight)},
                    linked_root=source,
                )
            weight.write_bytes(b"wrong weights")
            with self.assertRaisesRegex(ValueError, "changed"):
                verify_files(target.parent, pins, linked_root=source)
            with self.assertRaisesRegex(ValueError, "changed"):
                stage_asr(source, root / "stage", pins)

    def test_budget_data_and_sealed_input_guards(self):
        for field, value in (
            ("training", True),
            ("hard_wall_seconds", 14401),
            ("evaluation_labels_uploaded", True),
            ("panels", {"H150": 20}),
        ):
            plan = self.plan()
            plan[field] = value
            with self.assertRaises(ValueError):
                validate_plan(plan)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan = self.plan()
            stage_files(plan, root)
            plan["pins"]["bundle/visible.json"] = "wrong"
            with self.assertRaisesRegex(ValueError, "changed"):
                stage_files(plan, root)
            plan = self.plan()
            for field in ("files", "pins"):
                plan[field]["../outside"] = plan[field].pop("bundle/visible.json")
            with self.assertRaisesRegex(ValueError, "escapes"):
                stage_files(plan, root)

    def test_exact_notebook_uses_pinned_bytes_and_outer_deadline(self):
        concrete_path = type(Path())
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job = root / "input/job"
            plan = self.plan()
            report = seal(plan, b"pass\n", job)
            (root / "working").mkdir()
            code = "".join(
                json.loads((job / "kernel/notebook.ipynb").read_text())["cells"][0][
                    "source"
                ]
            )
            commands = []

            def mapped(value):
                value = str(value)
                return (
                    root / value.removeprefix("/kaggle/")
                    if value.startswith("/kaggle/")
                    else concrete_path(value)
                )

            class Process:
                def __init__(self, command, **kwargs):
                    self.pid = 1
                    commands.append((command, kwargs))

                def wait(self, timeout):
                    if not 10759 <= timeout <= 10760:
                        raise AssertionError("Incorrect outer deadline")
                    return 0

            with patch("pathlib.Path", mapped), patch("subprocess.Popen", Process):
                exec(compile(code, "exact-notebook", "exec"), {})  # noqa: S102 -- our generated notebook; subprocess is mocked
            self.assertEqual(len(commands), 1)
            self.assertTrue(commands[0][1]["start_new_session"])
            self.assertEqual(
                sha(root / "working/eval-plan.json"), report["plan_sha256"]
            )
            # Input drift must abort before another worker can start.
            (job / "input/eval-worker.py").write_bytes(b"raise RuntimeError()\n")
            with (
                patch("pathlib.Path", mapped),
                patch("subprocess.Popen", Process),
                self.assertRaisesRegex(ValueError, "worker changed"),
            ):
                exec(compile(code, "changed-notebook", "exec"), {})  # noqa: S102 -- our generated notebook; subprocess is mocked
            self.assertEqual(len(commands), 1)


if __name__ == "__main__":
    unittest.main()
