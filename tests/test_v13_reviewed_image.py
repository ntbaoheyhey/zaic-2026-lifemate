"""Fixed root decision and artificial CUDA/filesystem fixtures; no GPU imports."""

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_provenance_probe as p
import v13_reviewed_image as r
import v13_reviewed_sdpa as wrapper
from test_v13_provenance_probe import Distribution


def root_fixture(base):
    source = base / "torch/__init__.py"
    selected = {
        "version": r.ROOT["version"],
        "version_status": "match",
        "metadata_origin": str(base / ("torch-" + r.ROOT["version"] + ".dist-info")),
    }
    actual = {
        "status": "ok",
        "resolved_path": str(source),
        "sha256": r.ROOT["actual_sha256"],
        "bytes": r.ROOT["actual_bytes"],
    }
    candidate = {
        "metadata_origin": selected["metadata_origin"],
        "relative_path": "torch/__init__.py",
        "raw_record_line": "torch/__init__.py,sha256=A4fYuBGyiSh0eci_304drDpxskb5ONgtoTMc8tyL8AE,107845\n",
        "resolved_path": str(source),
        "version": r.ROOT["version"],
        "version_status": "match",
        "hash_format_status": "ok",
        "size_format_status": "ok",
        "decoded_sha256": r.ROOT["record_sha256"],
        "expected_bytes": r.ROOT["record_bytes"],
        "hash_status": "mismatch",
        "size_status": "mismatch",
    }
    module = {
        "file": str(source),
        "spec_origin": str(source),
        "origin_status": "match",
        "module_version": r.ROOT["version"],
        "binding": {
            "actual": actual,
            "candidates": [candidate],
            "stable": True,
            "record_format_status": "ok",
            "record_statuses": ["ok"],
            "integrity": False,
        },
    }
    image = {
        "/etc/git_commit": {"status": "ok", "text": r.ROOT["image_commit"] + "\n"},
        "/etc/build_date": {"status": "ok", "text": r.ROOT["image_build"] + "\n"},
    }
    return module, image, selected


class ReviewedRootTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.gettempdir()).resolve() / "t036-artificial-root"
        self.module, self.image, self.selected = root_fixture(self.base)

    def accept(self):
        return r.reviewed_root(self.module, self.image, self.selected)

    def test_exact_root_keeps_original_record_failure(self):
        self.assertEqual(
            self.accept(),
            {"accepted_reviewed_image_variant": True, "record_integrity": False},
        )
        self.assertFalse(self.module["binding"]["integrity"])
        self.assertEqual(
            self.module["binding"]["candidates"][0]["hash_status"], "mismatch"
        )

    def test_wrong_image_build_and_missing_refuse(self):
        for key in self.image:
            with self.subTest(key=key):
                before = copy.deepcopy(self.image)
                self.image[key]["text"] += "x"
                with self.assertRaises(ValueError):
                    self.accept()
                self.image = before
                self.image[key]["status"] = "missing"
                with self.assertRaises(ValueError):
                    self.accept()
                self.image = before

    def test_actual_hash_size_stability_and_missing_refuse(self):
        for key, value in [
            ("sha256", "0" * 64),
            ("bytes", r.ROOT["actual_bytes"] + 1),
            ("status", "missing"),
        ]:
            with self.subTest(key=key):
                module = copy.deepcopy(self.module)
                self.module["binding"]["actual"][key] = value
                with self.assertRaises(ValueError):
                    self.accept()
                self.module = module
        self.module["binding"]["stable"] = False
        with self.assertRaises(ValueError):
            self.accept()
        self.module["binding"]["stable"] = True
        self.module["binding"]["stable_through_boundary"] = False
        with self.assertRaises(ValueError):
            self.accept()

    def test_original_record_hash_size_path_version_and_duplicates_refuse(self):
        for key, value in [
            ("decoded_sha256", "0" * 64),
            ("expected_bytes", 1),
            ("relative_path", "other.py"),
            ("version", "2.10"),
            ("hash_format_status", "malformed"),
            ("metadata_origin", "wrong"),
            (
                "raw_record_line",
                '"torch/__init__.py",sha256=A4fYuBGyiSh0eci_304drDpxskb5ONgtoTMc8tyL8AE,107845\n',
            ),
        ]:
            with self.subTest(key=key):
                module = copy.deepcopy(self.module)
                self.module["binding"]["candidates"][0][key] = value
                with self.assertRaises(ValueError):
                    self.accept()
                self.module = module
        self.module["binding"]["candidates"] *= 2
        with self.assertRaises(ValueError):
            self.accept()

    def test_selected_and_active_origin_or_version_refuse(self):
        for key, value in [
            ("file", str(self.base / "wrong.py")),
            ("spec_origin", str(self.base / "wrong.py")),
            ("module_version", "2.0"),
            ("origin_status", "unresolved"),
        ]:
            with self.subTest(key=key):
                before = dict(self.module)
                self.module[key] = value
                with self.assertRaises(ValueError):
                    self.accept()
                self.module = before
        self.selected["version"] = "2.0"
        with self.assertRaises(ValueError):
            self.accept()


class MarkupSafeVersionTests(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.gettempdir()).resolve() / "t037-artificial-root"
        self.selected = {
            "name": "MarkupSafe",
            "expected_version": "3.0.4",
            "version": "3.0.4",
            "version_status": "match",
            "metadata_origin": str(base / "markupsafe-3.0.4.dist-info"),
        }
        origin = str(base / "markupsafe/__init__.py")
        row = {
            "metadata_origin": self.selected["metadata_origin"],
            "relative_path": "markupsafe/__init__.py",
            "resolved_path": origin,
            "version": "3.0.4",
            "path_status": "match",
            "version_status": "match",
            "hash_status": "match",
            "size_status": "match",
            "hash_format_status": "ok",
            "size_format_status": "ok",
            "decoded_sha256": r.MARKUPSAFE["source_sha256"],
            "expected_bytes": r.MARKUPSAFE["source_bytes"],
        }
        self.module = {
            "module_version": None,
            "version_status": "not_declared",
            "origin_status": "match",
            "file": origin,
            "spec_origin": origin,
            "binding": {
                "distribution": "markupsafe",
                "expected_version": "3.0.4",
                "actual": {
                    "resolved_path": origin,
                    "status": "ok",
                    "sha256": r.MARKUPSAFE["source_sha256"],
                    "bytes": r.MARKUPSAFE["source_bytes"],
                },
                "stable": True,
                "stable_through_boundary": True,
                "candidates": [row],
            },
        }

    def accept(self):
        return r.reviewed_markupsafe(self.module, self.selected)

    def test_absence_preserved_separately_from_metadata_acceptance(self):
        before = copy.deepcopy(self.module)
        self.assertEqual(
            self.accept(),
            {
                "raw_module_version": None,
                "raw_version_status": "not_declared",
                "acceptance": "metadata_authoritative_absent",
            },
        )
        self.assertEqual(self.module, before)

    def test_matching_declared_version_remains_explicit(self):
        self.module.update(module_version="3.0.4", version_status="match")
        self.assertEqual(self.accept()["acceptance"], "declared_exact")

    def test_conflicting_and_inconsistent_raw_pairs_refuse(self):
        for version, status in [
            (None, "match"),
            (None, "mismatch"),
            ("3.0.4", "not_declared"),
            ("3.0.4", "mismatch"),
            ("2.1.5", "match"),
            ("2.1.5", "mismatch"),
            ("", "not_declared"),
        ]:
            with self.subTest(version=version, status=status):
                self.module.update(module_version=version, version_status=status)
                with self.assertRaises(ValueError):
                    self.accept()
        self.module.update(module_version=None, version_status="not_declared")
        del self.module["module_version"]
        with self.assertRaises(ValueError):
            self.accept()

    def test_wrong_selected_distribution_version_origin_and_binding_refuse(self):
        for key, value in [
            ("name", "other"),
            ("version", "2.1.5"),
            ("expected_version", "2.1.5"),
            ("version_status", "mismatch"),
            ("metadata_origin", str(Path(self.selected["metadata_origin"]) / "other")),
        ]:
            with self.subTest(key=key):
                original = dict(self.selected)
                self.selected[key] = value
                with self.assertRaises(ValueError):
                    self.accept()
                self.selected = original
        for key in ["distribution", "expected_version"]:
            original = self.module["binding"][key]
            self.module["binding"][key] = "other"
            with self.assertRaises(ValueError):
                self.accept()
            self.module["binding"][key] = original

    def test_exact_source_and_active_file_spec_origin_required(self):
        for key, value in [
            ("sha256", "0" * 64),
            ("bytes", r.MARKUPSAFE["source_bytes"] + 1),
            ("status", "missing"),
            ("resolved_path", str(Path(self.module["file"]).parent / "other.py")),
        ]:
            with self.subTest(key=key):
                original = copy.deepcopy(self.module)
                self.module["binding"]["actual"][key] = value
                with self.assertRaises(ValueError):
                    self.accept()
                self.module = original
        for key in ["file", "spec_origin", "origin_status"]:
            original = copy.deepcopy(self.module)
            self.module[key] += "changed"
            with self.assertRaises(ValueError):
                self.accept()
            self.module = original

    def test_record_hash_size_version_path_and_stability_required(self):
        for key, value in [
            ("decoded_sha256", "0" * 64),
            ("expected_bytes", 1),
            ("relative_path", "other.py"),
            ("resolved_path", "other.py"),
            ("version", "2.1.5"),
            ("version_status", "mismatch"),
            ("hash_status", "mismatch"),
            ("size_status", "mismatch"),
            ("hash_format_status", "malformed"),
            ("metadata_origin", "other"),
        ]:
            with self.subTest(key=key):
                original = copy.deepcopy(self.module)
                self.module["binding"]["candidates"][0][key] = value
                with self.assertRaises(ValueError):
                    self.accept()
                self.module = original
        for key in ["stable", "stable_through_boundary"]:
            original = copy.deepcopy(self.module)
            self.module["binding"][key] = False
            with self.assertRaises(ValueError):
                self.accept()
            self.module = original


class CudaEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.wheel = self.base / "nvidia/cu13/lib/libcudart.so.13"
        self.wheel.parent.mkdir(parents=True)
        self.wheel.write_bytes(b"artificial CUDA")
        self.driver = self.base / "driver/libcuda.so.580.95.05"
        self.driver.parent.mkdir()
        self.driver.write_bytes(b"artificial driver")
        self.required = {"nvidia-cuda-runtime": "13.0.96"}
        self.dist = Distribution(
            self.base, "nvidia-cuda-runtime", "13.0.96", [self.wheel]
        )
        self.dists = [self.dist]
        self.paths = [self.wheel, self.driver]
        self.index = 0

    def maps(self):
        return "".join(
            f"0000-ffff r-xp 00000000 00:00 1 {path}\n" for path in self.paths
        )

    def run_audit(self, previous=None, **kwargs):
        self.index += 1
        defaults = {
            "distributions": self.dists,
            "selector": lambda _: self.dist,
            "maps_reader": self.maps,
            "driver_reader": lambda: {
                "version": "580.95.05",
                "gpu_versions": ["580.95.05"] * 2,
            },
        }
        defaults.update(kwargs)
        with patch.object(r, "DRIVER_ROOTS", (str(self.driver.parent),)):
            return r.cuda_evidence(
                self.required,
                self.base / f"evidence-{self.index}.json",
                previous=previous,
                **defaults,
            )

    def test_required_wheel_and_explicit_driver_have_distinct_binding(self):
        report = self.run_audit()
        self.assertTrue(report["valid"], report)
        kinds = {x["classification"]: x for x in report["mappings"]}
        self.assertEqual(len(kinds["required_nvidia_wheel"]["owners"]), 1)
        self.assertEqual(kinds["system_nvidia_driver"]["owners"], [])
        self.assertEqual(report["driver"]["version"], "580.95.05")

    def test_wrong_wheel_hash_size_and_missing_refuse_durably(self):
        self.wheel.write_bytes(b"x")
        report = self.run_audit()
        self.assertFalse(report["valid"])
        self.assertIn("RECORD", report["error"]["message"])
        self.assertEqual(
            json.loads((self.base / "evidence-1.json").read_text()), report
        )
        self.wheel.unlink()
        self.assertFalse(self.run_audit()["valid"])

    def test_wrong_selected_version_and_unbound_cuda_refuse(self):
        self.dist.version = "wrong"
        self.assertFalse(self.run_audit()["valid"])
        self.dist.version = "13.0.96"
        unknown = self.wheel.parent / "libmystery.so.1"
        unknown.write_bytes(b"unknown")
        self.paths.append(unknown)
        report = self.run_audit()
        self.assertFalse(report["valid"])
        self.assertEqual(report["mappings"][-1]["classification"], "unbound_cuda")

    def test_unknown_driver_basename_and_driver_outside_system_roots_refuse(self):
        other = self.base / "libcuda.so.580.95.05"
        other.write_bytes(b"wrong root")
        self.paths.append(other)
        self.assertFalse(self.run_audit()["valid"])
        self.paths.pop()
        other = self.driver.parent / "libnvidia-unknown.so.1"
        other.write_bytes(b"unknown driver")
        self.paths.append(other)
        self.assertFalse(self.run_audit()["valid"])

    def test_inactive_duplicate_metadata_retained_without_wrong_import_claim(self):
        old = Distribution(self.base, "nvidia-cuda-runtime", "12.0", [])
        old.record.unlink()
        self.dists.insert(0, old)
        report = self.run_audit()
        self.assertTrue(report["valid"], report)
        self.assertEqual(len(report["distributions"]), 2)
        self.assertEqual(report["distributions"][0]["record"]["status"], "missing")

    def test_new_lazy_mapping_and_original_rehash(self):
        before = self.run_audit()
        other = self.wheel.parent / "libcudart_extra.so.13"
        other.write_bytes(b"new lazy file")
        self.dist = Distribution(
            self.base, "nvidia-cuda-runtime", "13.0.96", [self.wheel, other]
        )
        self.dists = [self.dist]
        self.paths.append(other)
        after = self.run_audit(previous=before)
        self.assertTrue(after["valid"], after)
        self.assertEqual(after["new_mappings"], [str(other)])
        self.assertEqual(len(after["original_rechecks"]), 2)
        self.driver.write_bytes(b"changed original driver")
        self.assertFalse(self.run_audit(previous=before)["valid"])

    def test_deleted_unmapped_and_unstable_file_refuse(self):
        before = self.run_audit()
        self.paths[0] = str(self.wheel) + " (deleted)"
        self.assertFalse(self.run_audit()["valid"])
        self.paths.pop(0)
        self.assertFalse(self.run_audit(previous=before)["valid"])
        self.paths = [self.wheel, self.driver]
        fingerprint = p.fingerprint

        def unstable(path):
            result = fingerprint(path)
            if Path(path) == self.wheel:
                result["status"] = "changed"
            return result

        with patch.object(p, "fingerprint", unstable):
            self.assertFalse(self.run_audit()["valid"])

    def test_fixed_selector_excludes_unrelated_and_catches_unknown_cuda(self):
        text = (
            self.maps()
            + "0000-ffff r-xp 0 0 0 /usr/lib/libc.so.6\n0000-ffff r-xp 0 0 0 /usr/local/cuda/lib64/libunknown.so.1\n"
        )
        items = r.selected_mappings(text, [self.base])
        self.assertEqual(len(items), 3)
        self.assertTrue(any(i["path"].endswith("libunknown.so.1") for i in items))


class WrapperTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.calls = []

    def run_wrapper(
        self, *, component_error=False, post_error=False, before_valid=True
    ):
        def deps(phase, previous):
            self.calls.append(phase)
            if phase == "cuda-after" and post_error:
                raise OSError("missing post evidence")
            return {"valid": before_valid, "mappings": []}

        def component(output, runtime):
            self.calls.append("component")
            if component_error:
                raise ValueError("failed arithmetic")
            return {"complete": True, "classification": "non_reproduction_on_fixture"}

        with patch.object(wrapper, "accept_modules", return_value={"valid": True}):
            return wrapper.execute(
                {"packages": {}},
                self.base / "run",
                observe=lambda _: {},
                dependency_observer=deps,
                component=component,
            )

    def test_post_evidence_required_after_success(self):
        report = self.run_wrapper()
        self.assertTrue(report["complete"])
        self.assertEqual(self.calls, ["cuda-before", "component", "cuda-after"])
        self.assertFalse(report["readiness_granted"])

    def test_post_evidence_collected_after_component_failure(self):
        report = self.run_wrapper(component_error=True)
        self.assertFalse(report["complete"])
        self.assertEqual(self.calls[-1], "cuda-after")
        self.assertIn("error", report)

    def test_missing_post_evidence_invalidates_component_inference(self):
        report = self.run_wrapper(post_error=True)
        self.assertFalse(report["complete"])
        self.assertTrue(report["component_complete"])
        self.assertEqual(report["classification"], "incomplete_or_failed")
        self.assertIn("post_cuda_error", report)

    def test_pre_gate_failure_does_not_run_component(self):
        report = self.run_wrapper(before_valid=False)
        self.assertFalse(report["component_started"])
        self.assertEqual(self.calls, ["cuda-before"])

    def guarded(self, mutation=False, operation_error=False):
        source = self.base / "source.py"
        source.write_bytes(b"approved source")
        fingerprint = p.fingerprint(source)

        def operation():
            if mutation:
                source.write_bytes(b"changed in final route")
            if operation_error:
                raise ValueError("component final route failed")
            return {"complete": True, "classification": "artificial"}

        def guard():
            self.calls.append("final_guard")
            if not p.same_file(fingerprint, p.fingerprint(source)):
                raise ValueError("final source drift")

        def deps(phase, previous):
            self.calls.append(phase)
            return {"valid": True}

        with patch.object(wrapper, "accept_modules", return_value={"valid": True}):
            return wrapper.execute(
                {"packages": {}},
                self.base / "guarded",
                observe=lambda _: {},
                dependency_observer=deps,
                component=lambda output, runtime: wrapper.guarded_component(
                    output, operation, guard
                ),
            )

    def test_final_source_mutation_refuses_and_still_captures_post_cuda(self):
        report = self.guarded(mutation=True)
        self.assertFalse(report["complete"])
        self.assertEqual(self.calls, ["cuda-before", "final_guard", "cuda-after"])
        source = json.loads((self.base / "guarded/source-after.json").read_text())
        self.assertFalse(source["valid"])
        self.assertIn("final source drift", source["error"]["message"])

    def test_final_guard_runs_after_component_error_and_preserves_both_errors(self):
        report = self.guarded(mutation=True, operation_error=True)
        self.assertFalse(report["complete"])
        source = json.loads((self.base / "guarded/source-after.json").read_text())
        self.assertIn("component_error", source)
        self.assertIn("error", source)
        self.assertEqual(self.calls[-1], "cuda-after")

    def test_final_unchanged_source_has_durable_acceptance(self):
        self.assertTrue(self.guarded()["complete"])
        source = json.loads((self.base / "guarded/source-after.json").read_text())
        self.assertTrue(source["guard_attempted"] and source["valid"])


if __name__ == "__main__":
    unittest.main()
