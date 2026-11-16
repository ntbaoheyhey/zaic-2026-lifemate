"""Fake distributions and active module files; no host package repair or imports."""

import base64
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from v13_runtime_origins import audit_origins, mapped_torch_libraries


class Distribution:
    def __init__(self, root, name, version, files, record=True):
        self.root, self.metadata, self.version = root, {"Name": name}, version
        self._path = root / (name + "-" + version + ".dist-info")
        rows = []
        for path in files:
            raw = path.read_bytes()
            encoded = (
                base64.urlsafe_b64encode(hashlib.sha256(raw).digest())
                .decode()
                .rstrip("=")
            )
            rows.append(f"{path.relative_to(root)},sha256={encoded},{len(raw)}\n")
        rows.append(str(self._path.relative_to(root) / "RECORD") + ",,\n")
        self.record = "".join(rows) if record else None

    def locate_file(self, name):
        return self.root / name

    def read_text(self, name):
        return self.record if name == "RECORD" else None


class OriginsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "module.py"
        self.path.write_bytes(b"approved module bytes")
        self.active = Distribution(self.root, "Example_Package", "2.0", [self.path])
        self.old = Distribution(self.root, "example-package", "1.0", [self.path])
        self.modules = {
            "example": SimpleNamespace(
                __file__=str(self.path),
                __spec__=SimpleNamespace(origin=str(self.path)),
                __version__="2.0",
            )
        }

    def audit(self, distributions=None, version="2.0", libraries=()):
        return audit_origins(
            {"example-package": "2.0"},
            {name: "example-package" for name in self.modules}
            or {"example": "example-package"},
            distributions=[self.old, self.active]
            if distributions is None
            else distributions,
            importer=self.modules.__getitem__,
            version=lambda name: version,
            libraries=libraries,
            version_modules=("example",),
        )

    def test_duplicate_metadata_retained_and_active_RECORD_binds(self):
        report = self.audit()
        self.assertTrue(report["valid"])
        self.assertEqual(
            [d["version"] for d in report["distributions"]], ["1.0", "2.0"]
        )
        self.assertEqual(
            report["modules"]["example"]["matches"][0]["distribution_index"], 1
        )
        self.assertEqual(report["selected_metadata"], {"example-package": "2.0"})

    def test_active_hash_version_origin_mismatch_fail_with_durable_inventory(self):
        self.path.write_bytes(b"wrong active bytes")
        report = self.audit()
        self.assertFalse(report["valid"])
        self.assertIn("RECORD", report["error"]["message"])
        self.assertEqual(len(report["distributions"]), 2)
        self.path.write_bytes(b"approved module bytes")
        report = self.audit(version="1.0")
        self.assertFalse(report["valid"])
        self.assertIn("version", report["error"]["message"])
        other = self.root / "wrong.py"
        other.write_bytes(self.path.read_bytes())
        self.modules["example"].__file__ = str(other)
        self.modules["example"].__spec__.origin = str(other)
        report = self.audit()
        self.assertFalse(report["valid"])
        self.assertIn("origin", report["error"]["message"])

    def test_missing_record_hash_and_spec_origin_refuse(self):
        for record in [None, "module.py,,21\n", "module.py,md5=abc,21\n"]:
            self.active.record = record
            self.assertFalse(self.audit()["valid"])
        self.modules["example"].__spec__.origin = None
        self.assertIn("unresolved", self.audit()["error"]["message"])

    def test_wrong_selected_distribution_and_import_failure_refuse(self):
        report = self.audit(distributions=[self.old])
        self.assertFalse(report["valid"])
        self.modules.clear()
        report = self.audit()
        self.assertFalse(report["valid"])
        self.assertEqual(len(report["distributions"]), 2)

    def test_active_module_version_refuses_even_when_metadata_passes(self):
        self.modules["example"].__version__ = "1.0"
        report = self.audit()
        self.assertFalse(report["valid"])
        self.assertIn("Active module version", report["error"]["message"])

    def test_submodule_internal_version_is_reported_without_package_comparison(self):
        self.modules["example.internal"] = SimpleNamespace(
            __file__=str(self.path),
            __spec__=SimpleNamespace(origin=str(self.path)),
            __version__="3.1",
        )
        report = self.audit()
        self.assertTrue(report["valid"])
        self.assertEqual(report["modules"]["example.internal"]["module_version"], "3.1")
        self.assertFalse(
            report["modules"]["example.internal"]["module_version_contract"]
        )
        self.assertTrue(report["modules"]["example"]["module_version_contract"])
        self.modules["example"].__version__ = "1.0"
        self.assertFalse(self.audit()["valid"])

    def test_loaded_library_RECORD_bound_and_drift_refuses(self):
        library = self.root / "extension.so"
        library.write_bytes(b"fake ELF")
        self.active = Distribution(
            self.root, "Example_Package", "2.0", [self.path, library]
        )
        report = self.audit(libraries=lambda: [(library, "example-package")])
        self.assertTrue(report["valid"])
        self.assertEqual(len(report["libraries"]), 1)
        library.write_bytes(b"changed ELF")
        self.assertFalse(self.audit(libraries=[(library, "example-package")])["valid"])

    def test_actual_maps_retains_torch_libs_and_refuses_missing_cuda(self):
        root = self.root / "torch"
        root.mkdir()
        init = root / "__init__.py"
        init.touch()
        library = root / "libtorch_cuda.so"
        library.write_bytes(b"fake ELF")
        maps = self.root / "maps"
        maps.write_text(f"0000-ffff r-xp 00000000 00:00 1 {library}\n" * 2)
        self.assertEqual(
            mapped_torch_libraries(init, maps), [(str(library.resolve()), "torch")]
        )
        maps.write_text("")
        with self.assertRaisesRegex(ValueError, "unavailable"):
            mapped_torch_libraries(init, maps)


if __name__ == "__main__":
    unittest.main()
