"""Finite native/VF contracts on artificial objects and wheel bindings."""

import importlib.machinery
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import test_v13_dynamic_modules as inherited
import v13_dynamic_modules as dynamic
from v13_runtime_lock import sha256

VF_SOURCE = """import types
class VFModule(types.ModuleType):
    def __init__(self, name):
        super().__init__(name)
        self.vf = torch._C._VariableFunctions
    def __getattr__(self, name):
        raise AssertionError('dynamic resolver called')
sys.modules[__name__] = VFModule(__name__)
"""


def export_fixture():
    case = inherited.dynamic_fixture()
    modules = case.modules
    root, core = modules["torch"], modules["torch._C"]
    root._C = core
    for name in sorted(dynamic.NATIVE_EXPORTS, key=lambda n: (n.count("."), n)):
        parent = dynamic.NATIVE_PARENTS[name]
        attribute = dynamic.REQUIRED_EXPORT_KEYS.get(name, name.rsplit(".", 1)[1])
        child = types.ModuleType(name)
        modules[parent].__dict__[attribute] = child
        modules[name] = child
    core._VariableFunctions = object()
    path = case.add_member("torch/_VF.py", VF_SOURCE.encode())
    namespace = {
        "__name__": "torch._VF",
        "__file__": str(path),
        "__spec__": importlib.machinery.ModuleSpec("torch._VF", None, origin=str(path)),
        "torch": root,
        "sys": types.SimpleNamespace(modules=modules),
    }
    exec(compile(VF_SOURCE, str(path), "exec"), namespace)  # noqa: S102 - artificial fixture only
    root._VF = modules["torch._VF"]
    case.vf_globals = namespace
    case.enterContext(
        patch.dict(
            dynamic.SOURCE_HASHES,
            {
                "torch/__init__.py": sha256(Path(root.__file__).read_bytes()),
                "torch/_VF.py": sha256(VF_SOURCE.encode()),
            },
        )
    )
    return case


class ExportModuleTests(unittest.TestCase):
    def fixture(self):
        case = export_fixture()
        self.addCleanup(case.doCleanups)
        return case

    def assert_refusal(self, case, name):
        report = case.observe(require_dynamic=True)
        self.assertFalse(report["accepted"])
        self.assertTrue(report["complete_observation"])
        self.assertEqual(len(report["mappings"]), 2)
        self.assertTrue(report["final_rechecks"])
        entries = {row["name"]: row for row in report["modules"]}
        self.assertTrue(entries["torch.ops"]["accepted"])
        item = entries.get(name)
        if item is not None:
            self.assertFalse(item["accepted"])
            self.assertIn("raw", item)
            self.assertIn("native_root", item)
            self.assertIn("root", item)
            self.assertIn("hops" if name in dynamic.NATIVE_EXPORTS else "methods", item)
        return report

    def test_all_52_and_both_boundaries(self):
        case = self.fixture()
        before = case.observe("before.json", require_dynamic=True)
        after = case.observe("after.json", require_dynamic=True, previous=before)
        for report in (before, after):
            self.assertTrue(report["accepted"], report)
            entries = {row["name"]: row for row in report["modules"]}
            self.assertEqual(len(dynamic.NAMES), 52)
            self.assertTrue(all(entries[n]["accepted"] for n in dynamic.NAMES))
            self.assertTrue(all(x["same_file"] for x in report["final_rechecks"]))
        self.assertTrue(
            any(x["boundary"] == "previous" for x in after["final_rechecks"])
        )
        self.assertEqual(len(dynamic.NATIVE_EXPORTS), 38)

    def test_each_required_registry_object_missing(self):
        for name in sorted(dynamic.NAMES):
            with self.subTest(name=name):
                case = self.fixture()
                del case.modules[name]
                report = case.observe(require_dynamic=True)
                self.assertFalse(report["accepted"])
                self.assertTrue(
                    any(name in x.get("missing", []) for x in report["errors"])
                )
                self.assertEqual(len(report["mappings"]), 2)

    def test_every_native_parent_export_substitution(self):
        for name in sorted(dynamic.NATIVE_EXPORTS):
            with self.subTest(name=name):
                case = self.fixture()
                parent = dynamic.NATIVE_PARENTS[name]
                fields = case.modules[parent].__dict__
                child = case.modules[name]
                for key in [key for key, value in fields.items() if value is child]:
                    fields[key] = types.ModuleType(name)
                self.assert_refusal(case, name)

    def test_every_new_name_and_spec_refusal_retains_relationships(self):
        for name in sorted(dynamic.NATIVE_EXPORTS | {"torch._VF"}):
            for failure in ("name", "spec"):
                with self.subTest(name=name, failure=failure):
                    case = self.fixture()
                    module = case.modules[name]
                    if failure == "name":
                        module.__name__ = "changed"
                    else:
                        module.__spec__ = object()
                    self.assert_refusal(case, name)

    def test_native_nested_parent_root_and_file_refusals(self):
        name = "torch._C._dynamo.eval_frame"
        for failure in (
            "parent_registry",
            "root_export",
            "root_type",
            "leaf_type",
            "file",
            "static_file",
            "missing_spec",
            "native_path",
        ):
            with self.subTest(failure=failure):
                case = self.fixture()
                modules = case.modules
                if failure == "parent_registry":
                    modules["torch._C._dynamo"] = types.ModuleType("torch._C._dynamo")
                elif failure == "root_export":
                    modules["torch"]._C = object()
                elif failure == "root_type":
                    modules["torch._C"] = object()
                elif failure == "leaf_type":

                    class Fake(types.ModuleType):
                        pass

                    fake = Fake(name)
                    modules[name] = modules["torch._C._dynamo"].eval_frame = fake
                elif failure == "file":
                    modules[name].__file__ = None
                elif failure == "static_file":

                    class Fake(types.ModuleType):
                        __file__ = None

                    fake = Fake(name)
                    modules[name] = modules["torch._C._dynamo"].eval_frame = fake
                elif failure == "missing_spec":
                    del modules[name].__spec__
                else:
                    modules["torch._C"].__file__ = str(
                        case.site / "torch/_C.alternate.so"
                    )
                    modules["torch._C"].__spec__.origin = modules["torch._C"].__file__
                self.assert_refusal(case, name)

    def test_alias_and_complete_matching_keys_before_common_refusal(self):
        case = self.fixture()
        name = "torch._C._dynamo.autograd_compiler"
        parent = case.modules["torch._C._dynamo"]
        parent.second_key = case.modules[name]
        before = case.observe("before.json", require_dynamic=True)
        self.assertTrue(before["accepted"])
        row = next(x for x in before["modules"] if x["name"] == name)
        self.assertEqual(
            row["hops"][-1]["matching_keys"], ["compiled_autograd", "second_key"]
        )
        case.modules[name].__spec__ = object()
        after = case.observe("after.json", require_dynamic=True)
        row = next(x for x in after["modules"] if x["name"] == name)
        self.assertFalse(row["accepted"])
        self.assertEqual(
            row["hops"][-1]["matching_keys"], ["compiled_autograd", "second_key"]
        )

    def test_observed_key_membership_and_fixed_parent(self):
        name = "torch._C._dynamo.eval_frame"
        for failure in (None, "wrong_parent", "no_membership", "registry_substitution"):
            with self.subTest(failure=failure):
                case = self.fixture()
                child = case.modules[name]
                parent = case.modules["torch._C._dynamo"]
                del parent.eval_frame
                if failure is None:
                    parent.observed_key = child
                elif failure == "wrong_parent":
                    case.modules["torch._C"].wrong_parent_key = child
                elif failure == "registry_substitution":
                    parent.observed_key = child
                    case.modules[name] = types.ModuleType(name)
                report = case.observe(require_dynamic=True)
                self.assertEqual(report["accepted"], failure is None)
                self.assertEqual(len(report["mappings"]), 2)

    def test_suffix_only_fake_alias_refuses(self):
        case = self.fixture()
        name = "torch._C._dynamo.autograd_compiler"
        parent = case.modules["torch._C._dynamo"]
        parent.autograd_compiler = parent.compiled_autograd
        del parent.compiled_autograd
        self.assert_refusal(case, name)

    def test_reviewed_source_and_wheel_binding_refusals(self):
        for failure in (
            "altered",
            "reviewed_digest",
            "upstream",
            "owner",
            "outside",
            "native_hash",
        ):
            with self.subTest(failure=failure):
                case = self.fixture()
                path = case.site / "torch/__init__.py"
                if failure == "altered":
                    path.write_text("# changed\n")
                elif failure == "reviewed_digest":
                    dynamic.SOURCE_HASHES["torch/__init__.py"] = "0" * 64
                elif failure == "upstream":
                    case.references["torch"]["records"]["torch/__init__.py"][
                        "sha256"
                    ] = "0" * 64
                elif failure == "owner":
                    record = case.references["torch"]["records"].pop(
                        "torch/__init__.py"
                    )
                    case.references["numpy"]["records"]["torch/__init__.py"] = record
                elif failure == "outside":
                    root = case.modules["torch"]
                    root.__file__ = str(case.root / "outside.py")
                    root.__spec__.origin = root.__file__
                else:
                    Path(case.modules["torch._C"].__file__).write_text(
                        "changed native\n"
                    )
                self.assert_refusal(case, "torch._C._acc")

    def test_vf_export_class_method_and_namespace_refusals(self):
        for failure in (
            "target",
            "singleton",
            "class_export",
            "base",
            "method_globals",
            "filename",
            "method_name",
            "extra_method",
            "namespace_name",
            "namespace_spec",
            "namespace_file",
            "namespace_torch",
            "source_bytes",
            "source_hash",
            "missing_method",
        ):
            with self.subTest(failure=failure):
                case = self.fixture()
                modules, namespace = case.modules, case.vf_globals
                wrapper = modules["torch._VF"]
                cls = type(wrapper)
                if failure == "target":
                    wrapper.vf = object()
                elif failure == "singleton":
                    modules["torch"]._VF = object()
                elif failure == "class_export":
                    namespace["VFModule"] = object()
                elif failure == "base":

                    class Fake(cls):
                        pass

                    fake = Fake("torch._VF")
                    modules["torch._VF"] = modules["torch"]._VF = fake
                elif failure == "method_globals":
                    old = cls.__getattr__
                    cls.__getattr__ = types.FunctionType(
                        old.__code__, dict(namespace), old.__name__
                    )
                elif failure == "filename":
                    cls.__getattr__.__code__ = cls.__getattr__.__code__.replace(
                        co_filename="elsewhere.py"
                    )
                elif failure == "method_name":
                    cls.__getattr__.__qualname__ = "VFModule.other"
                elif failure == "extra_method":
                    cls.extra = lambda self: None
                elif failure == "namespace_name":
                    namespace["__name__"] = "torch.other"
                elif failure == "namespace_spec":
                    namespace["__spec__"] = None
                elif failure == "namespace_file":
                    namespace["__file__"] = str(case.root / "other.py")
                elif failure == "namespace_torch":
                    namespace["torch"] = object()
                elif failure == "source_bytes":
                    Path(namespace["__file__"]).write_text("# changed\n")
                elif failure == "source_hash":
                    dynamic.SOURCE_HASHES["torch/_VF.py"] = "0" * 64
                else:
                    del cls.__getattr__
                self.assert_refusal(case, "torch._VF")

    def test_unknown_export_still_refused(self):
        case = self.fixture()
        module = types.ModuleType("torch._C.unreviewed")
        case.modules[module.__name__] = case.modules["torch._C"].unreviewed = module
        report = case.observe(require_dynamic=True)
        self.assertFalse(report["accepted"])
        row = next(x for x in report["modules"] if x["name"] == module.__name__)
        self.assertEqual(row["kind"], "unknown_dynamic")
        self.assertEqual(len(report["mappings"]), 2)

    def test_late_source_mutation_preserves_previous_rechecks(self):
        case = self.fixture()
        before = case.observe("before.json", require_dynamic=True)
        self.assertTrue(before["accepted"])
        path = case.site / "torch/_VF.py"
        self.assertIn(str(path.resolve()), before["tracked"])
        path.write_text("# late source change\n")
        after = case.observe("after.json", require_dynamic=True, previous=before)
        self.assertFalse(after["accepted"])
        self.assertTrue(
            any(
                x["boundary"] == "previous" and not x["same_file"]
                for x in after["final_rechecks"]
            )
        )
