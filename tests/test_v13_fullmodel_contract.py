"""CPU-only regression checks for the new immutable outer contract."""

import copy
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_fullmodel_contract as contract


class FullmodelContractTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.names = ("t044_fixture_first", "t044_fixture_second")
        (self.root / (self.names[0] + ".py")).write_text("VALUE = 17\n")
        (self.root / (self.names[1] + ".py")).write_text(
            "from t044_fixture_first import VALUE\nRESULT = VALUE + 1\n"
        )
        self.manifest = {
            "files_sha256": {
                path.name: contract.sha256(path) for path in self.root.iterdir()
            }
        }
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))
        self.pin = contract.sha256(self.root / "manifest.json")
        for name, value in (
            ("INNER_MODULES", self.names),
            ("INNER_MANIFEST_SHA", self.pin),
        ):
            patcher = patch.object(contract, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for name in self.names:
            self.addCleanup(sys.modules.pop, name, None)

    def test_closed_inventory_and_explicit_dependency_imports(self):
        before = list(sys.path)
        loaded = contract.load_inner(self.root)
        self.assertEqual(loaded[self.names[1]].RESULT, 18)
        self.assertEqual(sys.path, before)
        self.assertEqual(set(contract.guard_inner(self.root, loaded)), set(self.names))

    def test_unexpected_member_refuses_before_import(self):
        (self.root / "unreviewed.py").write_text("raise RuntimeError('executed')")
        with self.assertRaisesRegex(ValueError, "inventory"):
            contract.load_inner(self.root)
        self.assertTrue(all(name not in sys.modules for name in self.names))

    def test_changed_source_refuses_before_import(self):
        (self.root / (self.names[0] + ".py")).write_text("VALUE = 18\n")
        with self.assertRaisesRegex(ValueError, "identity"):
            contract.load_inner(self.root)
        self.assertTrue(all(name not in sys.modules for name in self.names))

    def test_changed_manifest_refuses(self):
        with (self.root / "manifest.json").open("a") as stream:
            stream.write("\n")
        with self.assertRaisesRegex(ValueError, "manifest"):
            contract.load_inner(self.root)

    def test_same_byte_symlink_refuses(self):
        original = self.root / (self.names[0] + ".py")
        target = self.root.parent / (self.root.name + "-source.py")
        target.write_bytes(original.read_bytes())
        self.addCleanup(target.unlink)
        original.unlink()
        original.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            contract.load_inner(self.root)

    def test_preexisting_name_refuses_without_mutation(self):
        existing = types.ModuleType(self.names[1])
        sys.modules[self.names[1]] = existing
        with self.assertRaisesRegex(ValueError, "already imported"):
            contract.load_inner(self.root)
        self.assertIs(sys.modules[self.names[1]], existing)
        self.assertNotIn(self.names[0], sys.modules)

    def test_registry_substitution_refuses(self):
        loaded = contract.load_inner(self.root)
        sys.modules[self.names[0]] = types.ModuleType(self.names[0])
        with self.assertRaisesRegex(ValueError, "origin changed"):
            contract.guard_inner(self.root, loaded)

    def test_post_import_source_mutation_refuses(self):
        loaded = contract.load_inner(self.root)
        (self.root / (self.names[0] + ".py")).write_text("VALUE = 19\n")
        with self.assertRaisesRegex(ValueError, "identity"):
            contract.guard_inner(self.root, loaded)

    def test_spec_origin_substitution_refuses(self):
        loaded = contract.load_inner(self.root)
        loaded[self.names[0]].__spec__.origin = str(self.root / "elsewhere.py")
        with self.assertRaisesRegex(ValueError, "origin changed"):
            contract.guard_inner(self.root, loaded)

    def test_partial_import_failure_cleans_own_names(self):
        path = self.root / (self.names[1] + ".py")
        path.write_text("raise RuntimeError('fixture load failure')\n")
        self.manifest["files_sha256"][path.name] = contract.sha256(path)
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))
        pin = contract.sha256(self.root / "manifest.json")
        with (
            patch.object(contract, "INNER_MANIFEST_SHA", pin),
            self.assertRaisesRegex(RuntimeError, "fixture load failure"),
        ):
            contract.load_inner(self.root)
        self.assertTrue(all(name not in sys.modules for name in self.names))


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        self.original = {"packages": {"common": "1", "old": "2"}, "lr": 0.0001}
        self.closure = {
            "packages": {"common": {"version": "1"}, "new": {"version": "3"}}
        }
        self.expected = {
            "only_changed_field": "packages",
            "old_count": 2,
            "effective_count": 2,
            "removed": {"old": "2"},
            "added": {"new": "3"},
            "common_equal": 1,
            "numerical_fields_equal": True,
        }

    def test_only_package_mapping_changes(self):
        original = copy.deepcopy(self.original)
        effective, receipt = contract.project_loader(
            self.original, self.closure, self.expected
        )
        self.assertEqual(
            effective, {"packages": {"common": "1", "new": "3"}, "lr": 0.0001}
        )
        self.assertEqual(receipt, self.expected)
        self.assertEqual(self.original, original)
        self.assertEqual(
            contract.verify_loader(
                self.original, effective, self.closure, self.expected
            ),
            receipt,
        )

    def test_numerical_field_change_refuses(self):
        effective, _ = contract.project_loader(
            self.original, self.closure, self.expected
        )
        effective["lr"] = 0.01
        with self.assertRaisesRegex(ValueError, "outside"):
            contract.verify_loader(
                self.original, effective, self.closure, self.expected
            )

    def test_missing_extra_and_wrong_version_refuse(self):
        for mutation in ("missing", "extra", "wrong_version"):
            with self.subTest(mutation=mutation):
                closure = copy.deepcopy(self.closure)
                if mutation == "missing":
                    del closure["packages"]["new"]
                elif mutation == "extra":
                    closure["packages"]["unknown"] = {"version": "1"}
                else:
                    closure["packages"]["common"]["version"] = "2"
                with self.assertRaisesRegex(ValueError, "projection"):
                    contract.project_loader(self.original, closure, self.expected)


class ActualInitialTests(unittest.TestCase):
    def setUp(self):
        self.default = {
            "tensors": {"adapter": {"finite": True, "sha256": "a" * 64}},
            "non_tensor_sha256": "b" * 64,
            "devices": {"adapter": "cuda:0"},
            "flags": {
                "deterministic_algorithms": False,
                "deterministic_warn_only": False,
                "cudnn_benchmark": False,
            },
            "frozen": {"sha256": "c" * 64},
            "frozen_devices": {"base": "cuda:1"},
            "metadata": {"identity": {"manifest_sha256": contract.INNER_MANIFEST_SHA}},
        }
        self.strict = copy.deepcopy(self.default)
        self.strict["flags"]["deterministic_algorithms"] = True

    def test_only_registered_policy_difference_is_accepted(self):
        original = copy.deepcopy(self.strict)
        receipt = contract.compare_initial(self.default, self.strict)
        self.assertEqual(receipt["excluded_fields"], ["flags.deterministic_algorithms"])
        self.assertEqual(self.strict, original)

    def test_each_state_category_mismatch_refuses(self):
        for field in contract.INITIAL_FIELDS - {"flags"}:
            with self.subTest(field=field):
                changed = copy.deepcopy(self.strict)
                if field == "tensors":
                    changed[field]["adapter"]["sha256"] = "d" * 64
                else:
                    changed[field] = "different"
                with self.assertRaises(ValueError):
                    contract.compare_initial(self.default, changed)

    def test_warn_only_and_other_flags_refuse(self):
        for field in (
            "deterministic_algorithms",
            "deterministic_warn_only",
            "cudnn_benchmark",
        ):
            with self.subTest(field=field):
                changed = copy.deepcopy(self.strict)
                changed["flags"][field] = not changed["flags"][field]
                with self.assertRaises(ValueError):
                    contract.compare_initial(self.default, changed)

    def test_nonfinite_and_missing_state_refuse(self):
        changed = copy.deepcopy(self.strict)
        changed["tensors"]["adapter"]["finite"] = False
        with self.assertRaises(ValueError):
            contract.compare_initial(self.default, changed)
        del changed["devices"]
        with self.assertRaises(ValueError):
            contract.compare_initial(self.default, changed)

    def test_unique_actual_A0_is_required(self):
        row = {"kind": "live_boundary", "boundary": "A0", "snapshot": self.default}
        self.assertIs(contract.actual_initial([row]), self.default)
        for audit in ([], [row, row], [{**row, "boundary": "B0"}]):
            with self.subTest(audit=audit), self.assertRaises(ValueError):
                contract.actual_initial(audit)


if __name__ == "__main__":
    unittest.main()
