"""Artificial filesystem/import provenance, without importing public runtimes."""

import ast
import base64
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_provenance_probe as p


class Distribution:
    def __init__(self, base, name, version, files):
        self.base, self.version = base, version
        self.metadata = {"Name": name, "Version": version}
        self._path = base / f"{name}-{version}.dist-info"
        self._path.mkdir(exist_ok=True)
        self.record = self._path / "RECORD"
        lines = []
        for path in files:
            raw = path.read_bytes()
            digest = (
                base64.urlsafe_b64encode(hashlib.sha256(raw).digest())
                .decode()
                .rstrip("=")
            )
            lines.append(f"{path.relative_to(base)},sha256={digest},{len(raw)}\n")
        self.record.write_text("".join(lines))
        (self._path / "WHEEL").write_text("Wheel-Version: 1.0\n")
        (self._path / "INSTALLER").write_text("pip\n")

    def locate_file(self, relative):
        return self.base / relative


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.output = self.base / "output"
        self.required = {
            "torch": "2.11.0+cu128",
            "numpy": "2.1.3",
            "packaging": "25.0",
            "markupsafe": "3.0.2",
        }
        self.modules, files = {}, {name: [] for name in self.required}
        for name, dist in p.MODULES.items():
            path = self.base / name.replace(".", "/") / "__init__.py"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(("# public artificial " + name + "\n").encode())
            files[dist].append(path)
            self.modules[name] = SimpleNamespace(
                __file__=str(path), __spec__=SimpleNamespace(origin=str(path))
            )
            if name in p.ROOT_VERSIONS:
                self.modules[name].__version__ = self.required[dist]
        self.modules["numpy._core._multiarray_umath"].__version__ = "3.1"
        self.library = self.base / "torch/lib/libtorch_cuda.so"
        self.library.parent.mkdir()
        self.library.write_bytes(b"fake shared library")
        files["torch"].append(self.library)
        self.distributions = {
            name: Distribution(self.base, name, version, files[name])
            for name, version in self.required.items()
        }
        self.root = self.base / "torch/__init__.py"

    def inventory(self, extra=()):
        return p.inventory(
            self.required, list(self.distributions.values()) + list(extra)
        )

    def binding(self, extra=()):
        rows, handles = self.inventory(extra)
        return p.bind_file(self.root, "torch", self.required["torch"], rows, handles)

    def observe(self, stage="post-import", **kwargs):
        defaults = {
            "import_modules": True,
            "distributions": list(self.distributions.values()),
            "selector": self.distributions.__getitem__,
            "importer": self.modules.__getitem__,
            "library_reader": lambda _: {
                "paths": [{"path": str(self.library), "deleted_mapping": False}],
                "complete": True,
            },
            "image_reader": lambda path, limit: {
                "path": str(path),
                "limit": limit,
                "status": "missing",
            },
        }
        defaults.update(kwargs)
        return p.observe(stage, self.required, self.output, **defaults)

    def test_expected_actual_rows_and_valid_binding(self):
        result = self.binding()
        self.assertTrue(result["integrity"])
        row = result["candidates"][0]
        self.assertEqual(row["decoded_sha256"], result["actual"]["sha256"])
        self.assertEqual(row["expected_bytes"], result["actual"]["bytes"])
        self.assertIn("torch/__init__.py,sha256=", row["raw_record_line"])
        self.assertEqual(len(row["record_sha256"]), 64)

    def test_wrong_hash_size_and_both_remain_distinct(self):
        dist = self.distributions["torch"]
        original = dist.record.read_text()
        for mode in ("hash", "size", "both"):
            values = original.splitlines()[0].split(",")
            if mode in ("hash", "both"):
                values[1] = "sha256=" + base64.urlsafe_b64encode(
                    b"x" * 32
                ).decode().rstrip("=")
            if mode in ("size", "both"):
                values[2] = "999"
            dist.record.write_text(
                ",".join(values) + "\n" + "\n".join(original.splitlines()[1:]) + "\n"
            )
            result = self.binding()
            self.assertFalse(result["integrity"])
            row = result["candidates"][0]
            self.assertEqual(
                row["hash_status"], "mismatch" if mode in ("hash", "both") else "match"
            )
            self.assertEqual(
                row["size_status"], "mismatch" if mode in ("size", "both") else "match"
            )
            self.assertIn("sha256", result["actual"])

    def test_absent_malformed_and_missing_binding(self):
        dist = self.distributions["torch"]
        dist.record.unlink()
        result = self.binding()
        self.assertEqual(result["record_statuses"], ["missing"])
        self.assertFalse(result["integrity"])
        dist.record.write_text("torch/__init__.py,bad,wrong\ninvalid,row\n")
        rows, _ = self.inventory()
        result = self.binding()
        self.assertEqual(result["record_format_status"], "malformed")
        self.assertEqual(result["candidates"][0]["hash_format_status"], "malformed")
        self.assertEqual(result["candidates"][0]["size_format_status"], "malformed")
        self.assertEqual(
            rows[0]["record_errors"][0]["raw_record_line"], "invalid,row\n"
        )
        dist.record.write_text("unrelated.py,,0\n")
        self.assertEqual(self.binding()["path_status"], "missing_binding")

    def test_all_duplicate_bindings_preserved_including_wrong_version(self):
        old = Distribution(self.base, "Torch", "1.0", [self.root])
        result = self.binding([old])
        self.assertEqual(len(result["candidates"]), 2)
        self.assertEqual(
            [r["version_status"] for r in result["candidates"]], ["match", "mismatch"]
        )
        self.assertFalse(result["integrity"])

    def test_unreadable_and_changed_file_evidence(self):
        with patch.object(
            Path, "open", side_effect=PermissionError("artificial unreadable")
        ):
            self.assertEqual(p.fingerprint(self.root)["status"], "unreadable")
        rows, handles = self.inventory()
        original = p.fingerprint
        calls = []

        def changing(path):
            value = original(path)
            calls.append(path)
            if len(calls) == 1:
                self.root.write_bytes(b"changed public file")
            return value

        with patch.object(p, "fingerprint", side_effect=changing):
            result = p.bind_file(
                self.root, "torch", self.required["torch"], rows, handles
            )
        self.assertFalse(result["stable"])
        self.assertFalse(result["integrity"])
        self.assertNotEqual(
            result["actual"]["sha256"], result["after_collection"]["sha256"]
        )

    def test_missing_file_and_spec_mismatch_do_not_stop_other_imports(self):
        self.root.unlink()
        self.modules["numpy"].__spec__.origin = str(self.base / "different.py")
        report = self.observe()
        self.assertTrue(report["complete"])
        self.assertEqual(
            report["modules"]["torch"]["binding"]["actual"]["status"], "missing"
        )
        self.assertEqual(report["modules"]["numpy"]["origin_status"], "unresolved")
        self.assertEqual(len(report["modules"]), 10)
        self.assertTrue(
            report["modules"]["markupsafe._speedups"]["binding"]["integrity"]
        )

    def test_root_version_and_internal_version_contracts(self):
        self.modules["torch"].__version__ = "wrong"
        report = self.observe()
        self.assertEqual(report["modules"]["torch"]["version_status"], "mismatch")
        internal = report["modules"]["numpy._core._multiarray_umath"]
        self.assertEqual(internal["module_version"], "3.1")
        self.assertEqual(internal["version_status"], "diagnostic_only")

    def test_fixed_public_source_bound_and_symlink_escape(self):
        rows, handles = self.inventory()
        dist = self.distributions["torch"]
        result = p.capture_root(dist, self.output, rows, handles, self.required)
        self.assertEqual(result["source"]["status"], "ok")
        blob = json.loads((self.output / result["source"]["capture"]).read_text())
        self.assertEqual(
            hashlib.sha256(blob["text"].encode()).hexdigest(), blob["sha256"]
        )
        self.assertEqual(blob["bytes"], len(blob["text"].encode()))
        self.root.write_bytes(b"#" * (p.LIMITS["source"] + 1))
        result = p.capture_root(dist, self.output, rows, handles, self.required)
        self.assertEqual(result["source"]["status"], "oversize")
        self.root.unlink()
        private = self.base / "not-public"
        private.write_text("DO NOT CAPTURE")
        self.root.symlink_to(private)
        result = p.capture_root(dist, self.output, rows, handles, self.required)
        self.assertIn("error", result)
        self.assertNotIn("source", result)

    def test_root_directory_symlink_and_nonstandard_distribution_refuse(self):
        dist = self.distributions["torch"]
        with (
            patch.object(
                dist,
                "locate_file",
                side_effect=lambda rel: (
                    self.base if not rel else self.base / "private" / "__init__.py"
                ),
            ),
            self.assertRaisesRegex(ValueError, "confinement"),
        ):
            p.public_root(dist)
        dist._path = self.base / "not-installed"
        with self.assertRaisesRegex(ValueError, "metadata"):
            p.public_root(dist)

    def test_bounded_metadata_and_fixed_image_names(self):
        path = self.base / "build-info"
        path.write_bytes(b"x" * 4097)
        self.assertEqual(p.bounded_text(path, 4096)["status"], "oversize")
        path.write_bytes(b"\xff")
        self.assertEqual(p.bounded_text(path, 4096)["status"], "unreadable")
        called = []

        def reader(path, limit):
            called.append((str(path), limit))
            return {"status": "missing"}

        self.observe(import_modules=False, image_reader=reader)
        self.assertEqual(called, [(name, 4096) for name in p.IMAGE_FILES])

    def test_three_boundaries_capture_import_mutation_and_preserve_old_report(self):
        before = self.observe("before-install", import_modules=False)
        before_bytes = (self.output / "before-install.json").read_bytes()
        pre = self.observe("post-install-pre-import", import_modules=False)
        order = []

        def importing(name):
            order.append(name)
            if name == "torch":
                self.root.write_bytes(b"# changed during import\r\n")
            return self.modules[name]

        post = self.observe(importer=importing)
        self.assertEqual(order, list(p.MODULES))
        self.assertEqual(
            before["roots"][0]["source"]["sha256"], pre["roots"][0]["source"]["sha256"]
        )
        self.assertNotEqual(
            pre["roots"][0]["source"]["sha256"], post["roots"][0]["source"]["sha256"]
        )
        self.assertFalse(post["roots"][0]["binding"]["integrity"])
        self.assertEqual(
            before_bytes, (self.output / "before-install.json").read_bytes()
        )
        self.assertEqual(len(list((self.output / "public-sources").glob("*.json"))), 2)
        self.assertEqual(
            len((self.output / "journal.jsonl").read_text().splitlines()), 3
        )
        with self.assertRaisesRegex(ValueError, "overwrite"):
            self.observe()

    def test_import_membership_and_failures_are_durable(self):
        calls = []

        def importer(name):
            on_disk = json.loads((self.output / "post-import.json").read_text())
            if calls:
                self.assertIn(calls[-1], on_disk["modules"])
            calls.append(name)
            if name in ("torch", "numpy"):
                raise ImportError("artificial failure")
            return self.modules[name]

        with patch.dict(sys.modules, {"packaging": self.modules["packaging"]}):
            report = self.observe(importer=importer)
        self.assertTrue(report["initial_modules"]["packaging"])
        self.assertEqual(calls, list(p.MODULES))
        self.assertEqual(report["modules"]["torch"]["error"]["type"], "ImportError")
        self.assertIn("binding", report["modules"]["markupsafe._speedups"])
        self.assertFalse(report["readiness_granted"])

    def test_no_runtime_file_is_modified_and_no_arithmetic_is_called(self):
        before = {str(f): f.read_bytes() for f in self.base.rglob("*") if f.is_file()}
        self.observe()
        self.assertTrue(all(Path(f).read_bytes() == raw for f, raw in before.items()))
        # Fake modules contain only file/spec/version fields: any tensor call fails.
        tree = ast.parse(Path(p.__file__).read_text())
        imports = [
            n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))
        ]
        self.assertFalse(any(getattr(n, "module", "") in p.MODULES for n in imports))

    def test_mapped_library_deleted_missing_and_unresolved_are_retained(self):
        maps = self.base / "maps"
        maps.write_text(f"0000-ffff r-xp 0000 00:00 1 {self.library} (deleted)\n")
        result = p.mapped_libraries([self.root], maps)
        self.assertTrue(result["paths"][0]["deleted_mapping"])
        maps.write_text("")
        self.assertFalse(p.mapped_libraries([self.root], maps)["complete"])
        maps.unlink()
        self.assertIn("error", p.mapped_libraries([self.root], maps))

    def test_module_contract_matches_accepted_t034_source(self):
        source = Path(__file__).resolve().parents[1] / "scripts/v13_sdpa_diagnostic.py"
        tree = ast.parse(source.read_text())
        inherited = next(
            ast.literal_eval(n.value)
            for n in tree.body
            if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "MODULES" for t in n.targets)
        )
        self.assertEqual(list(p.MODULES.items()), list(inherited.items()))


class PayloadTests(unittest.TestCase):
    def test_exact_inventory_limits_module_order_and_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = {
                "modules": list(p.MODULES.items()),
                "limits": p.LIMITS,
                "image_files": p.IMAGE_FILES,
            }
            (root / "config.json").write_text(json.dumps(config))

            def freeze():
                p.atomic(
                    root / "manifest.json",
                    {
                        "files_sha256": {
                            "config.json": p.fingerprint(root / "config.json")["sha256"]
                        }
                    },
                )
                return p.fingerprint(root / "manifest.json")["sha256"]

            pin = freeze()
            self.assertEqual(p.verify_payload(root, pin)["limits"], p.LIMITS)
            with self.assertRaisesRegex(ValueError, "approval"):
                p.verify_payload(root, "0" * 64)
            (root / "extra.py").touch()
            with self.assertRaisesRegex(ValueError, "inventory"):
                p.verify_payload(root, pin)
            (root / "extra.py").unlink()
            config["limits"] = dict(p.LIMITS, source=99999999)
            (root / "config.json").write_text(json.dumps(config))
            with self.assertRaisesRegex(ValueError, "pin"):
                p.verify_payload(root, pin)
            with self.assertRaisesRegex(ValueError, "capture scope"):
                p.verify_payload(root, freeze())


if __name__ == "__main__":
    unittest.main()
