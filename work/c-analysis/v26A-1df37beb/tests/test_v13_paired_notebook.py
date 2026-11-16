"""CPU-only input/approval boundaries; no foundation or package installation."""

import copy
import io
import json
import shutil
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_paired_notebook as notebook


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True) + "\n")


class PairedNotebookTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.package = self.root / "package"
        self.model = self.root / "foundation"
        write(self.model / "weights.json", {"artificial": True})
        files = {
            "runtime/readiness-config.json": {
                "model_files": {
                    "weights.json": notebook.digest(self.model / "weights.json")
                }
            },
            "runtime/requirements.txt": [],
            "scripts/v13_train_paired.py": {"artificial": True},
            "data/e5.jsonl": {"artificial": True},
        }
        for name, data in files.items():
            write(self.package / "bundle" / name, data)
        parent = {
            "files": {n: notebook.digest(self.package / "bundle" / n) for n in files},
            "shared_control": {"T-014": {"plan": "same"}, "T-027": {"plan": "same"}},
        }
        write(self.package / "bundle/manifest.json", parent)
        parent_sha = notebook.digest(self.package / "bundle/manifest.json")
        self.patcher = patch.object(notebook, "PARENT_SHA", parent_sha)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        write(self.package / "notebook.ipynb", {"artificial": True})
        self.manifest = {
            "kind": "v13-paired-local-notebook",
            "version": 1,
            "parent_manifest_sha256": parent_sha,
            "arms": list(notebook.ARMS),
            "approval_state": {
                "launch": False,
                "target_route": False,
                "numerical_readiness": False,
            },
            "shared_control": parent["shared_control"],
            "files": {
                str(p.relative_to(self.package)): notebook.digest(p)
                for p in self.package.rglob("*")
                if p.is_file()
            },
        }
        self.pin = self.freeze()
        self.approval = {
            "approved_by": "ARCH",
            "scope": "paired-original-train-execution",
            "outer_manifest_sha256": self.pin,
            "manifest_sha256": parent_sha,
            "launch_approved": True,
            "target_route_approved": True,
            "numerical_readiness_passed": True,
            "arms": ["e5-sequence"],
        }
        self.approval_path = self.root / "approval.json"
        write(self.approval_path, self.approval)

    def freeze(self):
        write(self.package / "launch-manifest.json", self.manifest)
        return notebook.digest(self.package / "launch-manifest.json")

    def test_four_input_layouts_preserve_every_inner_byte(self):
        for archived in (False, True):
            for nested in (False, True):
                with self.subTest(archived=archived, nested=nested):
                    base = self.root / f"layout-{archived}-{nested}"
                    inputs = base / "input"
                    folder = inputs / "owner/dataset/version" if nested else inputs
                    folder.mkdir(parents=True)
                    if archived:
                        with tarfile.open(
                            folder / "paired-training.tar.gz", "w:gz"
                        ) as archive:
                            archive.add(self.package, arcname="payload")
                    else:
                        shutil.copytree(self.package, folder / "payload")
                    actual, manifest = notebook.prepare_input(
                        inputs, base / "temp", self.pin
                    )
                    self.assertEqual(manifest, self.manifest)
                    self.assertEqual(
                        notebook.digest(actual / "bundle/manifest.json"),
                        notebook.PARENT_SHA,
                    )

    def test_missing_approval_and_each_gate_refuse_before_runner(self):
        runner = Mock()
        for key in self.approval:
            broken = dict(self.approval)
            broken.pop(key)
            write(self.approval_path, broken)
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "approval required"),
            ):
                notebook.launch(
                    self.package,
                    self.pin,
                    self.approval_path,
                    "e5-sequence",
                    self.model,
                    self.root / "result",
                    runner=runner,
                )
        with self.assertRaisesRegex(ValueError, "approval required"):
            notebook.launch(
                self.package,
                self.pin,
                None,
                "e5-sequence",
                self.model,
                self.root / "result",
                runner=runner,
            )
        runner.assert_not_called()

    def test_exact_gate_pass_runs_pinned_command_with_isolated_environment(self):
        runner = Mock()
        receipt = notebook.launch(
            self.package,
            self.pin,
            self.approval_path,
            "e5-sequence",
            self.model,
            self.root / "result",
            runner=runner,
        )
        self.assertEqual(receipt["commands"], 2)
        self.assertEqual(runner.call_count, 2)
        command = runner.call_args.args[0]
        self.assertEqual(
            command[command.index("--manifest-sha") + 1], notebook.PARENT_SHA
        )
        self.assertEqual(command[command.index("--arm") + 1], "e5-sequence")
        environment = runner.call_args.kwargs["env"]
        self.assertEqual(environment["HF_HUB_OFFLINE"], "1")
        self.assertEqual(
            environment["PYTHONPATH"].split(":"),
            [str(self.package / "bundle/scripts"), str(self.package / "bundle/src")],
        )
        self.assertFalse((self.root / "result").exists())

    def test_changed_model_or_source_refuses_before_runner(self):
        runner = Mock()
        write(self.model / "weights.json", {"changed": True})
        with self.assertRaisesRegex(ValueError, "foundation differs"):
            notebook.launch(
                self.package,
                self.pin,
                self.approval_path,
                "e5-sequence",
                self.model,
                self.root / "result",
                runner=runner,
            )
        (self.package / "bundle/data/e5.jsonl").write_text("mutated")
        with self.assertRaisesRegex(ValueError, "hash differs"):
            notebook.launch(
                self.package,
                self.pin,
                self.approval_path,
                "e5-sequence",
                self.model,
                self.root / "result",
                runner=runner,
            )
        runner.assert_not_called()

    def test_outer_identity_inventory_and_shared_control_are_bound(self):
        with self.assertRaisesRegex(ValueError, "identity"):
            notebook.verify_outer(self.package, "0" * 64)
        (self.package / "extra").write_text("extra")
        with self.assertRaisesRegex(ValueError, "inventory"):
            notebook.verify_outer(self.package, self.pin)
        (self.package / "extra").unlink()
        self.manifest["shared_control"] = {"changed": True}
        with self.assertRaisesRegex(ValueError, "shared control"):
            notebook.verify_outer(self.package, self.freeze())
        self.manifest["approval_state"]["launch"] = True
        with self.assertRaisesRegex(ValueError, "contract"):
            notebook.verify_outer(self.package, self.freeze())

    def test_ambiguous_input_and_unsafe_archive_refused(self):
        inputs = self.root / "ambiguous"
        shutil.copytree(self.package, inputs / "one")
        shutil.copytree(self.package, inputs / "two")
        with self.assertRaisesRegex(ValueError, "exactly one"):
            notebook.prepare_input(inputs, self.root / "temp1", self.pin)
        for name, link in [("../escape", False), ("payload/link", True)]:
            inputs = self.root / ("linked" if link else "traversal")
            inputs.mkdir()
            with tarfile.open(inputs / "paired-training.tar.gz", "w:gz") as archive:
                item = tarfile.TarInfo(name)
                if link:
                    item.type = tarfile.SYMTYPE
                    item.linkname = "outside"
                else:
                    item.size = 1
                archive.addfile(item, None if link else io.BytesIO(b"x"))
            with self.assertRaises(ValueError):
                notebook.prepare_input(
                    inputs, inputs.parent / (inputs.name + "temp"), self.pin
                )

    def test_notebook_embeds_exact_bootstrap_and_refuses_before_discovery(self):
        document = notebook.notebook_document()
        first, second = ["".join(c["source"]) for c in document["cells"]]
        self.assertEqual(first, Path(notebook.__file__).read_text())
        scope = {"__name__": "notebook"}
        exec(compile(first, "embedded", "exec"), scope)  # noqa: S102 - own generated code
        discover, launch = Mock(), Mock()
        scope.update(prepare_input=discover, launch=launch)
        approval = copy.deepcopy(self.approval)
        approval["manifest_sha256"] = scope["PARENT_SHA"]
        approval["target_route_approved"] = False
        write(self.approval_path, approval)
        environment = {
            "LIFEMATE_PAIRED_MANIFEST_SHA": self.pin,
            "LIFEMATE_PAIRED_APPROVAL": str(self.approval_path),
            "LIFEMATE_PAIRED_ARM": "e5-sequence",
            "LIFEMATE_PAIRED_MODEL": str(self.model),
        }
        with (
            patch.dict("os.environ", environment),
            self.assertRaisesRegex(ValueError, "approval required"),
        ):
            exec(compile(second, "entry", "exec"), scope)  # noqa: S102 - own notebook cell
        discover.assert_not_called()
        launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
