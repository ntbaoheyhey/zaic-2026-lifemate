"""Artificial finite dynamic exports, with actual installed/upstream file bindings."""

import base64
import csv
import importlib.machinery
import io
import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import test_v13_isolated_runtime as fixture_module
import v13_dynamic_modules as dynamic
import v13_runtime_lock as lock


def dynamic_fixture():
    case = fixture_module.IsolatedObservationTests()
    case.setUp()

    def member(name, content):
        path = case.site / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        prefix = case.site / "torch-1.0.dist-info"
        rows = list(csv.reader(io.StringIO((prefix / "RECORD").read_text())))
        rows = [row for row in rows if row[0] != name]
        digest = lock.sha256(content)
        rows.append(
            [
                name,
                "sha256="
                + base64.urlsafe_b64encode(bytes.fromhex(digest)).decode().rstrip("="),
                str(len(content)),
            ]
        )
        stream = io.StringIO()
        csv.writer(stream).writerows(rows)
        (prefix / "RECORD").write_text(stream.getvalue())
        case.references["torch"]["records"][name] = {
            "sha256": digest,
            "bytes": len(content),
        }
        return path

    def source_module(name, filename, text=None):
        path = member(filename, (text or "# synthetic source\n").encode())
        module = types.ModuleType(name)
        module.__file__ = str(path)
        module.__spec__ = importlib.machinery.ModuleSpec(name, None, origin=str(path))
        if text:
            exec(compile(text, str(path), "exec"), module.__dict__)  # noqa: S102 - synthetic fixture only
        return module

    torch = source_module("torch", "torch/__init__.py")
    case.modules["torch"] = torch
    prop_text = "import types\nclass PropModule(types.ModuleType):\n def __init__(self,m,name):\n  super().__init__(name)\n  self.m=m\n def __getattr__(self,name):\n  raise AssertionError('dynamic getter called')\nclass GenericModule(PropModule):\n pass\n"
    original = source_module("torch.backends", "torch/backends/__init__.py", prop_text)
    case.modules["torch.backends"] = original.GenericModule(original, "torch.backends")
    prop = original.PropModule
    for name, (cls_name, filename) in dynamic.BACKENDS.items():
        if name == "torch.backends":
            continue
        if name == "torch.backends.quantized":
            text = "import types\nclass QuantizedEngine(types.ModuleType):\n def __init__(self,m,name):\n  super().__init__(name)\n  self.m=m\n"
        else:
            text = "class " + cls_name + "(PropModule):\n pass\n"
        path = member(filename, text.encode())
        retained = types.ModuleType(name)
        retained.__file__ = str(path)
        retained.__spec__ = importlib.machinery.ModuleSpec(name, None, origin=str(path))
        retained.__dict__["PropModule"] = prop
        exec(compile(text, str(path), "exec"), retained.__dict__)  # noqa: S102 - synthetic fixture only
        case.modules[name] = retained.__dict__[cls_name](retained, name)
    for name, (defining_name, cls_name, attr, filename) in dynamic.DISPATCHERS.items():
        text = f"import types\nclass {cls_name}(types.ModuleType):\n __file__={filename!r}\n def __init__(self):\n  super().__init__({name!r})\n def __getattr__(self,name):\n  raise AssertionError('dynamic getter called')\n{attr}={cls_name}()\n"
        defining = source_module(defining_name, "torch/" + filename, text)
        case.modules[defining_name] = defining
        case.modules[name] = defining.__dict__[attr]
        torch.__dict__[attr] = case.modules[name]
    parent = source_module("torch._C", "torch/_C.cpython-313-x86_64-linux-gnu.so")
    case.modules["torch._C"] = parent
    for name in dynamic.EXTENSIONS:
        sub = types.ModuleType(name)
        sub.__file__ = parent.__file__
        parent.__dict__[name.rsplit(".", 1)[1]] = sub
        case.modules[name] = sub
    case.add_member = member
    return case


class DynamicModuleTests(unittest.TestCase):
    def fixture(self):
        case = dynamic_fixture()
        self.addCleanup(case.doCleanups)
        return case

    def test_all_thirteen_with_ordinary_native_and_final_bindings(self):
        case = self.fixture()
        before = {name: dict(vars(value)) for name, value in case.modules.items()}
        report = case.observe()
        self.assertTrue(report["accepted"], report)
        finite = [x for x in report["modules"] if x["name"] in dynamic.NAMES]
        self.assertEqual(len(finite), 13)
        self.assertEqual(
            {x["kind"] for x in finite},
            {"backend_proxy", "dispatcher_singleton", "extension_submodule"},
        )
        self.assertTrue(all(x["raw"]["spec"] is None for x in finite))
        self.assertEqual(
            before, {name: dict(vars(value)) for name, value in case.modules.items()}
        )
        self.assertTrue(all(x["same_file"] for x in report["final_rechecks"]))

    def test_identity_spoofs_fail_and_keep_later_evidence(self):
        for failure in (
            "name",
            "class",
            "retained",
            "singleton",
            "parent",
            "child_file",
            "spec",
            "unknown",
        ):
            with self.subTest(failure=failure):
                case = self.fixture()
                modules = case.modules
                proxy = modules["torch.backends.cudnn"]
                if failure == "name":
                    proxy.__name__ = "torch.backends.false"
                elif failure == "class":
                    fake = types.ModuleType("torch.backends.cudnn")
                    fake.m = proxy.m
                    modules["torch.backends.cudnn"] = fake
                elif failure == "retained":
                    proxy.m = modules["torch.backends"].m
                elif failure == "singleton":
                    modules["torch"].ops = object()
                elif failure == "parent":
                    modules["torch._C"]._autograd = object()
                elif failure == "child_file":
                    modules["torch._C._autograd"].__file__ = str(case.root / "fake.so")
                elif failure == "spec":
                    proxy.__spec__ = importlib.machinery.ModuleSpec(
                        "torch.backends.cudnn", None
                    )
                else:
                    modules["torch.unknown_dynamic"] = types.ModuleType(
                        "torch.unknown_dynamic"
                    )
                report = case.observe()
                self.assertFalse(report["accepted"])
                self.assertTrue(report["complete_observation"])
                self.assertEqual(len(report["mappings"]), 2)
                self.assertTrue(
                    any(x["name"] == "torch.ops" for x in report["modules"])
                )
                self.assertTrue(
                    any(not x["accepted"] and "raw" in x for x in report["modules"])
                )

    def test_source_owner_spec_and_method_origin_refusals(self):
        for failure in (
            "missing",
            "altered",
            "upstream",
            "owner",
            "outside",
            "retained_spec",
            "method",
        ):
            with self.subTest(failure=failure):
                case = self.fixture()
                proxy = case.modules["torch.backends.cudnn"]
                path = Path(proxy.m.__file__)
                if failure == "missing":
                    path.unlink()
                elif failure == "altered":
                    path.write_text("# altered\n")
                elif failure == "upstream":
                    case.references["torch"]["records"][
                        "torch/backends/cudnn/__init__.py"
                    ]["sha256"] = "0" * 64
                elif failure == "owner":
                    item = case.references["torch"]["records"].pop(
                        "torch/backends/cudnn/__init__.py"
                    )
                    case.references["numpy"]["records"][
                        "torch/backends/cudnn/__init__.py"
                    ] = item
                elif failure == "outside":
                    path = case.root / "outside.py"
                    path.write_text("# outside\n")
                    proxy.m.__file__ = str(path)
                    proxy.m.__spec__.origin = str(path)
                elif failure == "retained_spec":
                    proxy.m.__spec__ = None
                else:

                    def rogue(self):
                        return None

                    type(proxy).rogue = rogue
                report = case.observe()
                self.assertFalse(report["accepted"])
                self.assertEqual(len(report["mappings"]), 2)

    def test_raw_parent_and_singleton_evidence_survives_all_bad_specs(self):
        case = self.fixture()
        for name in dynamic.LEGACY_NAMES:
            case.modules[name].__spec__ = object()
        report = case.observe(require_dynamic=True)
        self.assertFalse(report["accepted"])
        finite = {x["name"]: x for x in report["modules"] if x["name"] in dynamic.NAMES}
        self.assertEqual(len(finite), 13)
        for name, item in finite.items():
            self.assertFalse(item["accepted"])
            self.assertIn("raw", item)
            if name in dynamic.BACKENDS:
                self.assertEqual(item["retained"]["name"], name)
            elif name in dynamic.DISPATCHERS:
                self.assertTrue(all(item["singleton"].values()))
                self.assertIn("defining_module", item)
            else:
                self.assertEqual(item["parent"]["name"], "torch._C")
                self.assertTrue(item["parent_export_same"])
        self.assertEqual(len(report["mappings"]), 2)

    def test_final_recheck_retains_all_new_defining_files(self):
        case = self.fixture()
        before = case.observe("before.json")
        self.assertTrue(before["accepted"])
        path = case.site / "torch/_classes.py"
        self.assertIn(str(path.resolve()), before["tracked"])
        path.write_text("# changed after observation\n")
        after = case.observe("after.json", previous=before)
        self.assertFalse(after["accepted"])
        self.assertTrue(
            any(
                x["boundary"] == "previous" and not x["same_file"]
                for x in after["final_rechecks"]
            )
        )

    def test_required_dynamic_and_fixed_roots_cannot_disappear(self):
        for name in ("torch.classes", "numpy"):
            with self.subTest(name=name):
                case = self.fixture()
                del case.modules[name]
                report = case.observe(require_dynamic=True)
                self.assertFalse(report["accepted"])
                self.assertEqual(len(report["mappings"]), 2)

    def test_malformed_ordinary_origin_retains_native_observations(self):
        case = self.fixture()
        case.modules["numpy"].__file__ = object()
        report = case.observe(require_dynamic=True)
        self.assertFalse(report["accepted"])
        self.assertEqual(len(report["mappings"]), 2)
