"""T039 CPU contracts: target closure and authentic wheel contents."""

import base64
import copy
import csv
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_runtime_lock as lock


def package(name="sample", version="1.0", requirements=()):
    filename = f"{name}-{version}-py3-none-any.whl"
    return {
        "version": version,
        "filename": filename,
        "url": "https://files.pythonhosted.org/packages/" + filename,
        "sha256": "a" * 64,
        "bytes": 100,
        "metadata_sha256": "b" * 64,
        "metadata_bytes": 50,
        "requires_python": ">=3.10",
        "requires_dist": list(requirements),
        "extras": [],
    }


class ClosureTests(unittest.TestCase):
    def setUp(self):
        self.direct = "sample==1.0\n"
        torch = package("torch", "2.11.0+cu130", ["sample[feature]>=1.0"])
        torch.update(
            filename="torch-2.11.0+cu130-cp313-cp313-manylinux_2_28_x86_64.whl",
            sha256=lock.TORCH_SHA,
            metadata_sha256=lock.TORCH_METADATA_SHA,
        )
        torch["url"] = "https://download-r2.pytorch.org/whl/cu130/" + torch["filename"]
        sample = package(
            requirements=[
                'child==2.0; extra == "feature" and sys_platform == "linux"',
                'windows-only==3; sys_platform == "win32"',
            ]
        )
        sample["extras"] = ["feature"]
        self.closure = {
            "target": dict(lock.TARGET),
            "platforms": list(lock.PLATFORMS),
            "complete": True,
            "errors": [],
            "metadata_only": True,
            "wheels_downloaded": 0,
            "direct_sha256": lock.sha256(self.direct.encode()),
            "direct_requirements": self.direct.splitlines(),
            "packages": {
                "torch": torch,
                "sample": sample,
                "child": package("child", "2.0"),
            },
            "total_wheel_bytes": 300,
        }

    def test_linux_markers_transitive_extras_and_original_pins(self):
        self.assertEqual(
            lock.validate_closure(self.closure, self.direct),
            {"packages": 3, "direct": 1},
        )

    def test_target_and_original_pin_changes_refuse(self):
        for field, value in [("sys_platform", "darwin"), ("python_version", "3.11")]:
            with self.subTest(field=field):
                altered = copy.deepcopy(self.closure)
                altered["target"][field] = value
                with self.assertRaises(ValueError):
                    lock.validate_closure(altered, self.direct)
        with self.assertRaises(ValueError):
            lock.validate_closure(self.closure, "sample==2.0\n")

    def test_wrong_dependency_version_and_missing_extra_refuse(self):
        for change in ("version", "extra", "missing"):
            with self.subTest(change=change):
                altered = copy.deepcopy(self.closure)
                if change == "version":
                    altered["packages"]["sample"]["requires_dist"][0] = "child==3"
                elif change == "extra":
                    altered["packages"]["sample"]["extras"] = []
                else:
                    del altered["packages"]["child"]
                with self.assertRaises(ValueError):
                    lock.validate_closure(altered, self.direct)

    def test_unreachable_or_url_dependency_refuses(self):
        for extra in (True, False):
            altered = copy.deepcopy(self.closure)
            if extra:
                altered["packages"]["unused"] = package("unused")
                altered["total_wheel_bytes"] += 100
            else:
                altered["packages"]["sample"]["requires_dist"].append(
                    "child @ https://example.invalid/child.whl"
                )
            with self.assertRaises(ValueError):
                lock.validate_closure(altered, self.direct)

    def test_untrusted_host_hash_or_incompatible_tags_refuse(self):
        for field, value in [
            ("url", "https://untrusted.invalid/sample-1.0-py3-none-any.whl"),
            ("sha256", "not-a-hash"),
            ("filename", "sample-1.0-cp312-cp312-manylinux_2_28_x86_64.whl"),
        ]:
            with self.subTest(field=field):
                altered = copy.deepcopy(self.closure)
                altered["packages"]["sample"][field] = value
                with self.assertRaises(ValueError):
                    lock.validate_closure(altered, self.direct)

    def test_official_torch_identity_is_not_a_configurable_exception(self):
        altered = copy.deepcopy(self.closure)
        altered["packages"]["torch"]["sha256"] = "c" * 64
        with self.assertRaisesRegex(ValueError, "Official Torch"):
            lock.validate_closure(altered, self.direct)


class WheelReferenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.metadata = b"Name: sample\nVersion: 1.0\nRequires-Python: >=3.10\n\n"
        self.spec = package()
        self.spec.update(
            metadata_sha256=lock.sha256(self.metadata),
            metadata_bytes=len(self.metadata),
        )

    def build(self, mutation=None):
        contents = {
            "sample/__init__.py": b"value = 1\n",
            "sample-1.0.dist-info/METADATA": self.metadata,
            "sample-1.0.dist-info/WHEEL": b"Wheel-Version: 1.0\nTag: py3-none-any\n",
            "startup.pth": b"import never_execute_this\n",
        }
        rows = []
        for name, data in contents.items():
            encoded = base64.urlsafe_b64encode(bytes.fromhex(lock.sha256(data)))
            rows.append(
                [name, "sha256=" + encoded.decode().rstrip("="), str(len(data))]
            )
        record_name = "sample-1.0.dist-info/RECORD"
        rows.append([record_name, "", ""])
        if mutation:
            mutation(contents, rows)
        output = io.StringIO()
        csv.writer(output).writerows(rows)
        contents[record_name] = output.getvalue().encode()
        path = self.root / self.spec["filename"]
        with zipfile.ZipFile(path, "w") as archive:
            for name, data in contents.items():
                archive.writestr(name, data)
        self.spec.update(
            sha256=lock.sha256(path.read_bytes()), bytes=path.stat().st_size
        )
        return path

    def test_authentic_artificial_wheel_records_hooks_without_execution(self):
        result = lock.wheel_reference(self.build(), self.spec)
        self.assertEqual(
            result["startup"], {"startup.pth": "import never_execute_this\n"}
        )
        self.assertEqual(len(result["records"]), 5)
        self.assertNotIn("never_execute_this", sys.modules)

    def test_modified_wheel_or_metadata_refuses(self):
        path = self.build()
        with path.open("ab") as stream:
            stream.write(b"mutation")
        with self.assertRaisesRegex(ValueError, "Wheel hash"):
            lock.wheel_reference(path, self.spec)
        path = self.build()
        self.spec["metadata_sha256"] = "c" * 64
        with self.assertRaisesRegex(ValueError, "METADATA"):
            lock.wheel_reference(path, self.spec)

    def test_record_inventory_duplicates_and_missing_hash_refuse(self):
        for mutation in (
            lambda contents, rows: rows.append(list(rows[0])),
            lambda contents, rows: rows.pop(0),
            lambda contents, rows: rows[0].__setitem__(1, ""),
        ):
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                lock.wheel_reference(self.build(mutation), self.spec)

    def test_record_hash_and_size_mismatch_refuse(self):
        for column, value in [(1, "sha256=" + "A" * 43), (2, "999")]:
            mutation = lambda contents, rows, c=column, v=value: rows[1].__setitem__(
                c, v
            )
            with self.subTest(column=column), self.assertRaises(ValueError):
                lock.wheel_reference(self.build(mutation), self.spec)

    def test_traversal_and_ambiguous_member_names_refuse(self):
        for name in ("../escape", "/absolute", "a//b", "a/./b", "a\\b"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                lock.safe_member(name)

    def test_bounded_startup_capture(self):
        mutation = lambda contents, rows: contents.__setitem__(
            "startup.pth", b"x" * (lock.STARTUP_LIMIT + 1)
        )
        with self.assertRaises(ValueError):
            lock.wheel_reference(self.build(mutation), self.spec)


if __name__ == "__main__":
    unittest.main()
