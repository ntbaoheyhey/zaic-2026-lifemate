"""Finite Triton contracts using artificial objects and installed file bindings."""

import base64
import csv
import importlib.machinery
import io
import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import test_v13_export_modules as inherited
import v13_triton_modules as triton
from v13_runtime_lock import sha256


def triton_fixture():
    case = inherited.export_fixture()
    case.add_distribution("triton")
    path = case.site / triton.NATIVE_MEMBER
    path.parent.mkdir(parents=True)
    content = b"artificial native Triton library"
    path.write_bytes(content)
    digest = sha256(content)
    record = case.site / "triton-1.0.dist-info/RECORD"
    rows = list(csv.reader(io.StringIO(record.read_text())))
    rows.append(
        [
            triton.NATIVE_MEMBER,
            "sha256="
            + base64.urlsafe_b64encode(bytes.fromhex(digest)).decode().rstrip("="),
            str(len(content)),
        ]
    )
    stream = io.StringIO()
    csv.writer(stream).writerows(rows)
    record.write_text(stream.getvalue())
    case.references["triton"]["records"][triton.NATIVE_MEMBER] = {
        "sha256": digest,
        "bytes": len(content),
    }
    root = types.ModuleType(triton.ROOT)
    root.__file__ = str(path)
    root.__spec__ = importlib.machinery.ModuleSpec(triton.ROOT, None, origin=str(path))
    case.modules[triton.ROOT] = root
    for name in sorted(triton.NAMES, key=lambda value: (value.count("."), value)):
        parent, key = triton.PARENTS[name]
        child = types.ModuleType(name)
        child.__file__ = root.__file__
        case.modules[parent].__dict__[key] = child
        case.modules[name] = child
    return case


class TritonModuleTests(unittest.TestCase):
    def fixture(self):
        case = triton_fixture()
        self.addCleanup(case.doCleanups)
        return case

    def assert_refusal(self, case, name):
        report = case.observe(require_dynamic=True, require_triton=True)
        self.assertFalse(report["accepted"])
        self.assertTrue(report["complete_observation"])
        self.assertEqual(len(report["mappings"]), 2)
        self.assertTrue(report["final_rechecks"])
        entries = {row["name"]: row for row in report["modules"]}
        self.assertTrue(entries["torch.ops"]["accepted"])
        item = entries[name]
        self.assertFalse(item["accepted"])
        for field in ("raw", "native_root", "bindings", "hops", "leaf_same"):
            self.assertIn(field, item)
        self.assertTrue(item["hops"])
        self.assertTrue(all("parent" in hop for hop in item["hops"]))
        return report

    def test_full_tree_and_both_boundaries_preserve_objects(self):
        case = self.fixture()
        original = {name: dict(vars(value)) for name, value in case.modules.items()}
        imported = set(sys.modules)
        before = case.observe("before.json", require_dynamic=True)
        after = case.observe(
            "after.json", previous=before, require_dynamic=True, require_triton=True
        )
        for report in (before, after):
            self.assertTrue(report["accepted"], report)
            inventory = report["triton_inventory"]
            self.assertEqual(len(inventory["present"]), 26)
            self.assertTrue(inventory["required"])
            entries = {row["name"]: row for row in report["modules"]}
            self.assertTrue(all(entries[name]["accepted"] for name in triton.NAMES))
            self.assertEqual(len(triton.NAMES), 25)
            self.assertTrue(all(row["same_file"] for row in report["final_rechecks"]))
        self.assertFalse(before["triton_inventory"]["mandatory"])
        self.assertTrue(after["triton_inventory"]["mandatory"])
        self.assertEqual(
            original, {name: dict(vars(value)) for name, value in case.modules.items()}
        )
        self.assertEqual(imported, set(sys.modules))

    def test_entire_absence_allowed_early_and_refused_final(self):
        case = self.fixture()
        for name in triton.TREE_NAMES:
            del case.modules[name]
        before = case.observe("before.json", require_dynamic=True)
        self.assertTrue(before["accepted"])
        self.assertFalse(before["triton_inventory"]["required"])
        after = case.observe("after.json", require_dynamic=True, require_triton=True)
        self.assertFalse(after["accepted"])
        self.assertEqual(
            after["triton_inventory"]["missing"], sorted(triton.TREE_NAMES)
        )
        self.assertEqual(len(after["mappings"]), 2)

    def test_each_missing_entry_refuses_at_both_boundaries(self):
        for name in sorted(triton.TREE_NAMES):
            with self.subTest(name=name):
                case = self.fixture()
                del case.modules[name]
                for mandatory in (False, True):
                    report = case.observe(
                        "mandatory-" + str(mandatory) + ".json",
                        require_dynamic=True,
                        require_triton=mandatory,
                    )
                    self.assertFalse(report["accepted"])
                    self.assertTrue(report["triton_inventory"]["required"])
                    self.assertIn(name, report["triton_inventory"]["missing"])
                    self.assertEqual(len(report["mappings"]), 2)

    def test_each_child_name_file_spec_refusal_retains_related_evidence(self):
        for name in sorted(triton.NAMES):
            for field, value in (
                ("__name__", "changed"),
                ("__file__", "other.so"),
                ("__spec__", object()),
            ):
                with self.subTest(name=name, field=field):
                    case = self.fixture()
                    setattr(case.modules[name], field, value)
                    self.assert_refusal(case, name)

    def test_each_required_parent_key_and_registry_identity(self):
        for name in sorted(triton.NAMES):
            for failure in (
                "missing_key",
                "alternate_only",
                "substitution",
                "registry_substitution",
            ):
                with self.subTest(name=name, failure=failure):
                    case = self.fixture()
                    parent, key = triton.PARENTS[name]
                    fields = vars(case.modules[parent])
                    child = case.modules[name]
                    if failure == "missing_key":
                        del fields[key]
                    elif failure == "alternate_only":
                        fields["alternate"] = fields.pop(key)
                    else:
                        replacement = types.ModuleType(name)
                        replacement.__dict__.update(vars(child))
                        if failure == "substitution":
                            fields[key] = replacement
                        else:
                            case.modules[name] = replacement
                    self.assert_refusal(case, name)

    def test_extra_aliases_are_retained_with_required_key(self):
        case = self.fixture()
        for name, (parent, key) in triton.PARENTS.items():
            vars(case.modules[parent])[key + "_alias"] = case.modules[name]
        report = case.observe(require_dynamic=True, require_triton=True)
        self.assertTrue(report["accepted"])
        for row in report["modules"]:
            if row["name"] in triton.NAMES:
                self.assertTrue(
                    all(len(hop["matching_keys"]) == 2 for hop in row["hops"])
                )

    def test_missing_raw_fields_and_wrong_exact_type(self):
        name = "triton._C.libtriton.nvidia.passes.hopper"
        for failure in (
            "missing_file",
            "missing_spec",
            "type",
            "parent_type",
            "static_file",
        ):
            with self.subTest(failure=failure):
                case = self.fixture()
                child = case.modules[name]
                if failure.startswith("missing_"):
                    del vars(child)["__" + failure.removeprefix("missing_") + "__"]
                else:

                    class Fake(types.ModuleType):
                        pass

                    target = (
                        triton.PARENTS[name][0] if failure == "parent_type" else name
                    )
                    replacement = Fake(target)
                    replacement.__dict__.update(vars(case.modules[target]))
                    if failure == "static_file":
                        Fake.__file__ = property(lambda self: "changed")
                    parent, key = triton.PARENTS[target]
                    case.modules[target] = vars(case.modules[parent])[key] = replacement
                self.assert_refusal(case, name)

    def test_root_origin_owner_and_native_bytes(self):
        for failure in (
            "name",
            "spec",
            "path",
            "owner",
            "bytes",
            "upstream_hash",
            "type",
        ):
            with self.subTest(failure=failure):
                case = self.fixture()
                root = case.modules[triton.ROOT]
                if failure == "name":
                    root.__name__ = "changed"
                elif failure == "spec":
                    root.__spec__ = None
                elif failure == "path":
                    root.__file__ = root.__spec__.origin = str(case.root / "outside.so")
                elif failure == "owner":
                    record = case.references["triton"]["records"].pop(
                        triton.NATIVE_MEMBER
                    )
                    case.references["torch"]["records"][triton.NATIVE_MEMBER] = record
                elif failure == "bytes":
                    Path(root.__file__).write_bytes(b"changed")
                elif failure == "upstream_hash":
                    case.references["triton"]["records"][triton.NATIVE_MEMBER][
                        "sha256"
                    ] = "0" * 64
                else:
                    case.modules[triton.ROOT] = types.SimpleNamespace(**vars(root))
                self.assert_refusal(case, "triton._C.libtriton.ir")

    def test_unknown_sibling_refused_with_or_without_native_file(self):
        for with_file in (False, True):
            case = self.fixture()
            child = types.ModuleType(triton.ROOT + ".unreviewed")
            if with_file:
                child.__file__ = case.modules[triton.ROOT].__file__
            case.modules[child.__name__] = child
            report = case.observe(require_dynamic=True, require_triton=True)
            self.assertFalse(report["accepted"])
            row = next(
                row for row in report["modules"] if row["name"] == child.__name__
            )
            self.assertFalse(row["accepted"])
            self.assertEqual(len(report["mappings"]), 2)

    def test_late_native_mutation_retains_previous_recheck(self):
        case = self.fixture()
        before = case.observe("before.json", require_dynamic=True)
        self.assertTrue(before["accepted"])
        Path(case.modules[triton.ROOT].__file__).write_bytes(b"late mutation")
        after = case.observe(
            "after.json", previous=before, require_dynamic=True, require_triton=True
        )
        self.assertFalse(after["accepted"])
        self.assertTrue(
            any(
                row["boundary"] == "previous" and not row["same_file"]
                for row in after["final_rechecks"]
            )
        )
