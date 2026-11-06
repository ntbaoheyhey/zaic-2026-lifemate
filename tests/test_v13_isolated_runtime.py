"""T039 complete isolated observations with artificial files, never public imports."""

import base64
import copy
import csv
import importlib.util
import io
import sys
import tempfile
import types
import unittest
from importlib import metadata
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_isolated_runtime as runtime
import v13_provenance_probe as p
import v13_reviewed_image as reviewed
import v13_runtime_lock as lock


class EnvironmentTests(unittest.TestCase):
    def test_child_loader_policy_preserves_parent_and_numerical_flags(self):
        parent = {
            "LD_LIBRARY_PATH": ":/old/cuda",
            "LD_PRELOAD": "bad.so",
            "LD_AUDIT": "audit.so",
            "PYTHONPATH": "/bad",
            "SETUPTOOLS_USE_DISTUTILS": "stdlib",
            "CUBLAS_WORKSPACE_CONFIG": ":4096:8",
        }
        original = dict(parent)
        child = runtime.child_environment(parent, is_directory=lambda _: True)
        self.assertEqual(parent, original)
        self.assertEqual(
            child,
            {
                "LD_LIBRARY_PATH": ":".join(runtime.LOADER_DIRECTORIES),
                "CUBLAS_WORKSPACE_CONFIG": ":4096:8",
            },
        )
        empty = runtime.child_environment(parent, is_directory=lambda _: False)
        self.assertNotIn("LD_LIBRARY_PATH", empty)

    def test_exact_startup_and_implementation_policy(self):
        reference = {
            "setuptools": {
                "sha256": runtime.SETUPTOOLS_WHEEL,
                "records": {
                    "_distutils_hack/__init__.py": runtime.STARTUP_IMPLEMENTATION
                },
                "startup": {
                    "distutils-precedence.pth": runtime.STARTUP[
                        "setuptools:distutils-precedence.pth"
                    ]["text"]
                },
            }
        }
        self.assertEqual(runtime.check_startup(reference), runtime.STARTUP)
        for case in ("unknown", "source", "wheel"):
            altered = copy.deepcopy(reference)
            if case == "unknown":
                altered["setuptools"]["startup"]["surprise.pth"] = "import bad\n"
            elif case == "source":
                altered["setuptools"]["records"]["_distutils_hack/__init__.py"][
                    "sha256"
                ] = "0" * 64
            else:
                altered["setuptools"]["sha256"] = "0" * 64
            with self.subTest(case=case), self.assertRaises(ValueError):
                runtime.check_startup(altered)


class IsolatedObservationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.site = self.root / "venv" / "site-packages"
        self.site.mkdir(parents=True)
        self.driver = self.root / "driver" / "libcuda.so.580.1"
        self.driver.parent.mkdir()
        self.driver.write_bytes(b"driver")
        self.references = {}
        self.packages = {}
        self.distributions = []
        self.files = {}
        self.modules = {}
        for name in sorted(set(p.MODULES.values())):
            self.add_distribution(name)
        for name, distribution in p.MODULES.items():
            file = self.files[distribution]
            self.modules[name] = types.SimpleNamespace(
                __file__=str(file), __spec__=types.SimpleNamespace(origin=str(file))
            )
        self.maps = lambda: "\n".join(
            f"1-2 r-xp 0 00:00 0 {path}"
            for path in [self.driver, self.site / "torch/lib/libtorch_cuda.so"]
        )

    def add_distribution(self, name):
        files = {f"{name}/__init__.py": b"# synthetic public root\n"}
        if name == "torch":
            files["torch/lib/libtorch_cuda.so"] = b"synthetic library"
        prefix = name + "-1.0.dist-info"
        data = f"Name: {name}\nVersion: 1.0\n\n".encode()
        files[prefix + "/METADATA"] = data
        records, upstream = [], {}
        for member, content in files.items():
            path = self.site / member
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            digest = lock.sha256(content)
            encoded = (
                base64.urlsafe_b64encode(bytes.fromhex(digest)).decode().rstrip("=")
            )
            records.append([member, "sha256=" + encoded, str(len(content))])
            upstream[member] = {"sha256": digest, "bytes": len(content)}
        records.append([prefix + "/RECORD", "", ""])
        stream = io.StringIO()
        csv.writer(stream).writerows(records)
        (self.site / prefix / "RECORD").write_text(stream.getvalue())
        self.files[name] = self.site / name / "__init__.py"
        self.references[name] = {
            "filename": name + ".whl",
            "sha256": "a" * 64,
            "bytes": 100,
            "records": upstream,
            "startup": {},
        }
        self.packages[name] = {
            "version": "1.0",
            "requires_dist": [],
            "metadata_sha256": lock.sha256(data),
            "metadata_bytes": len(data),
            "filename": name + ".whl",
            "sha256": "a" * 64,
            "bytes": 100,
        }
        self.distributions.append(metadata.Distribution.at(self.site / prefix))

    def observe(self, filename="runtime.json", **kwargs):
        options = {
            "distributions": self.distributions,
            "modules": self.modules,
            "maps_reader": self.maps,
            "driver_reader": lambda: {
                "version": "580.1",
                "gpu_versions": ["580.1", "580.1"],
            },
        }
        options.update(kwargs)
        with patch.object(reviewed, "DRIVER_ROOTS", (str(self.driver.parent),)):
            return runtime.observe(
                {"packages": self.packages},
                self.references,
                self.site,
                self.root / filename,
                **options,
            )

    def local_source(self):
        path = self.root / "inner" / "immutable.py"
        path.parent.mkdir()
        path.write_text("VALUE = 17\n")
        specification = importlib.util.spec_from_file_location("immutable", path)
        module = importlib.util.module_from_spec(specification)
        self.modules["immutable"] = module
        return {
            "immutable": {
                "module": module,
                "path": str(path),
                "sha256": p.fingerprint(path)["sha256"],
            }
        }

    def test_generated_component_joins_ordinary_module_and_mapping_inventory(self):
        path = self.root / "generated-cache" / "cuda_utils.so"
        path.parent.mkdir()
        path.write_bytes(b"explicit artificial generated extension")
        module = types.SimpleNamespace(__file__=str(path))
        self.modules["cuda_utils"] = module
        proof = {
            "accepted": True,
            "modules": {"cuda_utils": {"object_id": id(module), "accepted": True}},
            "presence": {"mapping_rows": [{"resolved_path": str(path)}]},
        }
        observer = types.SimpleNamespace(observe=lambda *args, **kwargs: proof)
        report = self.observe(generated_runtime=observer)
        self.assertTrue(report["accepted"], report)
        generated = [row for row in report["modules"] if row["name"] == "cuda_utils"]
        self.assertEqual(generated[0]["kind"], "generated_extension")
        self.assertTrue(
            any(
                row.get("classification") == "generated_extension"
                for row in report["mappings"]
            )
        )
        proof["accepted"] = False
        refused = self.observe("refused.json", generated_runtime=observer)
        self.assertFalse(refused["accepted"])
        self.assertTrue(all(row["accepted"] for row in refused["metadata"]))

    def test_generated_component_rejects_changed_registry_object(self):
        module = types.SimpleNamespace(__file__=str(self.root / "cuda_utils.so"))
        self.modules["cuda_utils"] = module
        observer = types.SimpleNamespace(
            observe=lambda *args, **kwargs: {
                "accepted": True,
                "modules": {
                    "cuda_utils": {"object_id": id(module) + 1, "accepted": True}
                },
            }
        )
        report = self.observe(generated_runtime=observer)
        self.assertFalse(report["accepted"])
        generated = [row for row in report["modules"] if row["name"] == "cuda_utils"]
        self.assertFalse(generated[0]["accepted"])

    def test_explicit_immutable_local_source_is_bound(self):
        sources = self.local_source()
        result = self.observe(local_sources=sources)
        self.assertTrue(result["accepted"], result["errors"])
        row = next(row for row in result["modules"] if row["name"] == "immutable")
        self.assertEqual(row["kind"], "immutable_local")
        self.assertTrue(row["accepted"])
        self.assertEqual(row["source"]["sha256"], sources["immutable"]["sha256"])

    def test_unknown_local_source_remains_rejected(self):
        self.local_source()
        result = self.observe()
        self.assertFalse(result["accepted"])
        self.assertFalse(
            next(row for row in result["modules"] if row["name"] == "immutable")[
                "accepted"
            ]
        )

    def test_local_binding_refusals_retain_raw_source(self):
        sources = self.local_source()
        original = self.modules["immutable"]
        for case in ("substitution", "sha", "spec", "loader"):
            with self.subTest(case=case):
                expected = {name: dict(value) for name, value in sources.items()}
                specification = importlib.util.spec_from_file_location(
                    "immutable", original.__file__
                )
                replacement = importlib.util.module_from_spec(specification)
                self.modules["immutable"] = replacement
                expected["immutable"]["module"] = replacement
                if case == "substitution":
                    expected["immutable"]["module"] = original
                elif case == "sha":
                    expected["immutable"]["sha256"] = "0" * 64
                elif case == "spec":
                    specification.origin = str(self.root / "wrong.py")
                else:
                    specification.loader = types.SimpleNamespace(
                        get_filename=lambda _: str(self.root / "wrong.py")
                    )
                result = self.observe(case + ".json", local_sources=expected)
                self.assertFalse(result["accepted"])
                row = next(
                    row for row in result["modules"] if row["name"] == "immutable"
                )
                self.assertFalse(row["accepted"])
                self.assertIn("raw", row)
                self.assertIn("source", row)

    def test_missing_local_source_is_rejected(self):
        sources = self.local_source()
        del self.modules["immutable"]
        result = self.observe(local_sources=sources)
        self.assertFalse(result["accepted"])
        self.assertTrue(
            any(row.get("missing") == ["immutable"] for row in result["errors"])
        )

    def test_local_source_late_mutation_is_rejected(self):
        sources = self.local_source()
        before = self.observe("local-before.json", local_sources=sources)
        Path(sources["immutable"]["path"]).write_text("VALUE = 18\n")
        after = self.observe("local-after.json", local_sources=sources, previous=before)
        self.assertFalse(after["accepted"])
        self.assertTrue(any(not row["same_file"] for row in after["final_rechecks"]))

    def test_complete_metadata_active_modules_native_and_final_rechecks(self):
        before = set(sys.modules)
        report = self.observe()
        self.assertTrue(report["complete_observation"])
        self.assertTrue(report["accepted"], report)
        self.assertEqual(len(report["metadata"]), 4)
        self.assertEqual(len(report["modules"]), 10)
        self.assertEqual(len(report["mappings"]), 2)
        self.assertTrue(all(x["same_file"] for x in report["final_rechecks"]))
        self.assertEqual(before & set(p.MODULES), set(sys.modules) & set(p.MODULES))

    def test_corrupt_early_module_does_not_hide_later_native_or_driver(self):
        self.files["markupsafe"].write_bytes(b"changed")
        report = self.observe()
        self.assertTrue(report["complete_observation"])
        self.assertFalse(report["accepted"])
        self.assertEqual(len(report["modules"]), 10)
        self.assertEqual(len(report["mappings"]), 2)
        self.assertTrue(report["driver"]["observed"])
        self.assertTrue(any(x["accepted"] for x in report["modules"]))

    def test_missing_or_unknown_distribution_fails_even_when_inactive(self):
        for case in ("missing", "unknown"):
            distributions = list(self.distributions)
            if case == "missing":
                distributions.pop()
            else:
                prefix = self.site / "unknown-1.0.dist-info"
                prefix.mkdir()
                (prefix / "METADATA").write_text("Name: unknown\nVersion: 1.0\n")
                (prefix / "RECORD").write_text("")
                distributions.append(metadata.Distribution.at(prefix))
            report = self.observe(case + ".json", distributions=distributions)
            self.assertFalse(report["accepted"])
            self.assertEqual(len(report["mappings"]), 2)

    def test_metadata_bytes_and_requires_dist_cannot_silently_change(self):
        path = self.site / "torch-1.0.dist-info/METADATA"
        path.write_text(path.read_text() + "Requires-Dist: unknown==1\n")
        report = self.observe()
        self.assertFalse(report["accepted"])
        self.assertEqual(len(report["metadata"]), 4)
        self.assertEqual(len(report["mappings"]), 2)

    def test_outside_module_and_unknown_cuda_mapping_fail(self):
        outside = self.root / "outside" / "site-packages" / "bad.py"
        outside.parent.mkdir(parents=True)
        outside.write_bytes(b"bad")
        self.modules["bad"] = types.SimpleNamespace(__file__=str(outside))
        extra = self.root / "libcudnn.so.9"
        extra.write_bytes(b"outside")
        report = self.observe(
            maps_reader=lambda: self.maps() + f"\n1-2 r-xp 0 00:00 0 {extra}"
        )
        self.assertFalse(report["accepted"])
        self.assertEqual(len(report["mappings"]), 3)

    def test_post_boundary_rehash_detects_drift_even_after_unmap(self):
        before = self.observe("before.json")
        self.assertTrue(before["accepted"])
        library = self.site / "torch/lib/libtorch_cuda.so"
        library.write_bytes(b"changed after arithmetic")
        report = self.observe(
            "after.json",
            previous=before,
            maps_reader=lambda: f"1-2 r-xp 0 00:00 0 {self.driver}",
        )
        self.assertFalse(report["accepted"])
        self.assertTrue(
            any(
                x["boundary"] == "previous" and not x["same_file"]
                for x in report["final_rechecks"]
            )
        )

    def test_fixed_module_wrong_distribution_refuses(self):
        self.modules["numpy"] = self.modules["torch"]
        report = self.observe()
        self.assertFalse(report["accepted"])

    def test_fixed_missing_or_outside_origin_never_silently_skips(self):
        outside = self.root / "plain-outside.py"
        outside.write_text("# outside without a site-packages component\n")
        for case, origin in [
            ("outside", str(outside)),
            ("missing", None),
            ("stdlib", str(Path(sys.base_prefix) / "lib" / "python3.13" / "types.py")),
        ]:
            self.modules["numpy"] = types.SimpleNamespace(
                __file__=origin, __spec__=types.SimpleNamespace(origin=origin)
            )
            report = self.observe(case + ".json")
            self.assertFalse(report["accepted"])
            self.assertEqual(len(report["modules"]), 10)
            self.assertEqual(len(report["mappings"]), 2)
            self.assertTrue(report["final_rechecks"])

    def test_driver_error_preserves_final_rechecks(self):
        def fail():
            raise RuntimeError("driver unavailable")

        report = self.observe(driver_reader=fail)
        self.assertFalse(report["accepted"])
        self.assertTrue(report["final_rechecks"])


if __name__ == "__main__":
    unittest.main()
