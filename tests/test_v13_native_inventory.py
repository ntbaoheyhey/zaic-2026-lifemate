"""Independent read-only observations on artificial distribution files."""

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_native_inventory as n
import v13_provenance_probe as p
import v13_reviewed_image as r
from test_v13_provenance_probe import Distribution


class NativeInventoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.initial_public_modules = p.module_state()
        self.required = {
            "torch": "2.11.0+cu130",
            "nvidia-cudnn-cu12": "9.27.0.42",
            "nvidia-cudnn-cu13": "9.19.0.56",
            "nvidia-nccl-cu12": "2.32.3",
            "nvidia-nccl-cu13": "2.28.9",
            "nvidia-cublas": "13.1.0.3",
        }
        self.cudnn = self.file("nvidia/cudnn/lib/libcudnn.so.9", b"old-cudnn")
        self.nccl = self.file("nvidia/nccl/lib/libnccl.so.2", b"old-nccl")
        self.valid = self.file("nvidia/z/lib/libcublas.so.13", b"consistent")
        self.driver = self.file("system/libcuda.so.580.1", b"driver")
        self.distributions = {}
        for name, version in self.required.items():
            files = (
                [self.cudnn]
                if "cudnn" in name
                else [self.nccl]
                if "nccl" in name
                else [self.valid]
                if name == "nvidia-cublas"
                else []
            )
            dist = Distribution(self.base, name, version, files)
            (dist._path / "METADATA").write_text(
                f"Name: {name}\nVersion: {version}\nRequires-Dist: sample==1\n\nBody ignored\n"
            )
            self.distributions[name] = dist
        self.cudnn.write_bytes(b"new-cudnn")
        self.distributions["nvidia-cudnn-cu12"] = Distribution(
            self.base,
            "nvidia-cudnn-cu12",
            self.required["nvidia-cudnn-cu12"],
            [self.cudnn],
        )
        self.nccl.write_bytes(b"new-nccl")
        self.distributions["nvidia-nccl-cu12"] = Distribution(
            self.base,
            "nvidia-nccl-cu12",
            self.required["nvidia-nccl-cu12"],
            [self.nccl],
        )
        self.paths = [self.cudnn, self.nccl, self.valid, self.driver]
        self.maps = lambda: "\n".join(
            f"1-2 r-xp 0 00:00 0 {path}" for path in self.paths
        )

    def file(self, relative, data):
        path = self.base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def observe(self, name="native.json", **kwargs):
        options = {
            "collect_maps": True,
            "distributions": list(self.distributions.values()),
            "selector": self.distributions.__getitem__,
            "maps_reader": self.maps,
            "driver_reader": lambda: {
                "version": "580.1",
                "gpu_versions": ["580.1", "580.1"],
            },
            "fixed_cudnn": self.cudnn,
        }
        options.update(kwargs)
        with patch.object(r, "DRIVER_ROOTS", (str(self.base / "system"),)):
            return n.native_observation(self.required, self.base / name, **options)

    def test_early_collision_preserves_later_collision_valid_driver_and_rechecks(self):
        result = self.observe()
        self.assertTrue(result["complete_observation"])
        self.assertFalse(result["all_bindings_accepted"])
        self.assertEqual(result["counts"]["conflicting_overlaps"], 2)
        self.assertEqual(result["counts"]["requested_mappings"], 4)
        self.assertEqual(result["counts"]["observed_mappings"], 4)
        self.assertEqual(result["counts"]["mapping_rechecks"], 4)
        self.assertEqual(result["counts"]["record_rechecks"], 6)
        self.assertEqual(
            [x["classification"] for x in result["mappings"]],
            ["required_nvidia_wheel"] * 3 + ["system_nvidia_driver"],
        )
        for item in result["mappings"][:2]:
            self.assertEqual(
                [o["acceptance"]["observed"] for o in item["owners"]], [True, False]
            )
        self.assertTrue(result["mappings"][2]["owners"][0]["acceptance"]["observed"])
        self.assertTrue(all(x["same_file"] for x in result["mapped_rechecks"]))
        self.assertTrue(result["driver"]["observed"])
        self.assertEqual(p.module_state(), self.initial_public_modules)

    def test_unknown_deleted_missing_and_independent_driver_error(self):
        unknown = self.file("nvidia/unknown/libmystery.so.1", b"unknown")
        self.paths.insert(1, unknown)
        self.valid.unlink()
        text = self.maps().replace(str(self.nccl), str(self.nccl) + " (deleted)")

        def driver_error():
            raise OSError("artificial driver query error")

        result = self.observe(maps_reader=lambda: text, driver_reader=driver_error)
        self.assertTrue(result["complete_observation"])
        self.assertFalse(result["all_bindings_accepted"])
        self.assertFalse(result["driver"]["observed"])
        by_path = {x["path"]: x for x in result["mappings"]}
        self.assertEqual(by_path[str(unknown)]["classification"], "unbound_cuda")
        self.assertTrue(by_path[str(self.nccl)]["deleted_mapping"])
        self.assertEqual(by_path[str(self.valid)]["actual"]["status"], "missing")
        self.assertEqual(len(result["mapped_rechecks"]), 5)

    def test_owner_exception_does_not_hide_next_owner_or_mapping(self):
        original = p.bind_file

        def bind(path, name, *args):
            if name == "nvidia-cudnn-cu12":
                raise RuntimeError("independent artificial owner error")
            return original(path, name, *args)

        with patch.object(p, "bind_file", side_effect=bind):
            result = self.observe()
        self.assertEqual(len(result["mappings"]), 4)
        self.assertFalse(result["mappings"][0]["owners"][0]["observed"])
        self.assertTrue(result["mappings"][0]["owners"][1]["observed"])
        self.assertTrue(result["mappings"][2]["owners"][0]["acceptance"]["observed"])

    def test_malformed_record_candidate_and_parse_error_do_not_hide_later_files(self):
        record = self.distributions["nvidia-cudnn-cu13"].record
        lines = record.read_text().splitlines()
        values = lines[0].split(",")
        values[1] = "sha256=not-valid"
        values[2] = "invalid"
        record.write_text(",".join(values) + '\n"unterminated\n')
        result = self.observe()
        self.assertEqual(len(result["mappings"]), 4)
        self.assertTrue(result["overlap_errors"])
        collision = result["overlaps"][0]
        self.assertFalse(collision["record_format_valid"])
        self.assertFalse(result["all_bindings_accepted"])

    def test_missing_selected_metadata_records_failure_and_attempts_all(self):
        def selector(name):
            if name == "nvidia-cudnn-cu12":
                raise KeyError("missing selected metadata")
            return self.distributions[name]

        result = self.observe(selector=selector)
        self.assertFalse(result["scope_valid"])
        self.assertEqual(len(result["selected_metadata"]), 6)
        self.assertEqual(len(result["mappings"]), 4)
        self.assertEqual(len(result["mapped_rechecks"]), 4)

    def test_iterator_failure_marks_incomplete_but_keeps_independent_maps(self):
        def distributions():
            yield self.distributions["nvidia-cublas"]
            raise OSError("enumeration failure")

        result = self.observe(distributions=distributions())
        self.assertFalse(result["complete_observation"])
        self.assertEqual(len(result["mappings"]), 4)
        self.assertTrue(result["errors"])

    def test_final_file_mutation_remains_visible(self):
        original = p.fingerprint
        counts = {}
        record = self.distributions["nvidia-cublas"].record

        def fingerprint(path):
            path = Path(path).resolve()
            counts[path] = counts.get(path, 0) + 1
            # Map itself, binding start/end, then item end precede final rehash.
            if path == self.valid.resolve() and counts[path] == 5:
                self.valid.write_bytes(b"changed-at-final-rehash")
                record.write_text(record.read_text() + "# malformed new row\n")
            return original(path)

        with patch.object(p, "fingerprint", side_effect=fingerprint):
            result = self.observe()
        final = next(
            x
            for x in result["mapped_rechecks"]
            if x["path"] == str(self.valid.resolve())
        )
        self.assertFalse(final["same_file"])
        self.assertFalse(result["all_bindings_accepted"])

    def test_initial_stage_fingerprints_only_fixed_binary_and_metadata(self):
        original = p.fingerprint
        seen = []

        def fingerprint(path):
            seen.append(Path(path))
            return original(path)

        with patch.object(p, "fingerprint", side_effect=fingerprint):
            result = self.observe(collect_maps=False)
        self.assertTrue(result["complete_observation"])
        self.assertEqual(result["mappings"], [])
        binaries = {path for path in seen if ".so" in path.name}
        self.assertEqual(binaries, {self.cudnn})
        self.assertEqual(set(result["dependencies"]), set(n.DEPENDENCIES))
        for value in result["dependencies"].values():
            self.assertEqual(value["value"]["requires_dist"], ["sample==1"])

    def test_record_mutation_and_read_failure_rechecked_independently(self):
        first = self.distributions["nvidia-cudnn-cu13"].record
        second = self.distributions["nvidia-nccl-cu13"].record

        def maps():
            first.write_text(first.read_text() + "# late mutation\n")
            second.unlink()
            return self.maps()

        result = self.observe(maps_reader=maps)
        checks = {x["metadata_origin"]: x for x in result["record_rechecks"]}
        self.assertFalse(checks[str(first.parent)]["same_file"])
        self.assertFalse(checks[str(second.parent)]["same_file"])
        self.assertEqual(checks[str(second.parent)]["value"]["status"], "missing")
        self.assertEqual(len(result["mapped_rechecks"]), 4)

    def test_changed_during_read_is_not_accepted(self):
        original = p.fingerprint

        def fingerprint(path):
            result = original(path)
            if Path(path).resolve() == self.valid.resolve():
                result.update(status="changed", stable_during_read=False)
            return result

        with patch.object(p, "fingerprint", side_effect=fingerprint):
            result = self.observe()
        row = next(x for x in result["mappings"] if x["path"] == str(self.valid))
        self.assertFalse(row["stable"])
        self.assertFalse(row["owners"][0]["acceptance"]["observed"])
        self.assertEqual(len(result["mappings"]), 4)

    def test_dependency_metadata_bounds_and_path_confinement(self):
        dist = self.distributions["torch"]
        metadata_file = dist._path / "METADATA"
        metadata_file.write_text("x" * (n.METADATA_LIMIT + 1))
        result = n.dependency_fields(dist)
        self.assertEqual(result["status"], "oversize")
        metadata_file.unlink()
        metadata_file.symlink_to(self.valid)
        self.assertEqual(n.dependency_fields(dist)["status"], "unreadable")

    def test_no_overwrite(self):
        self.observe()
        with self.assertRaises(ValueError):
            self.observe()

    def test_archived_binding_review_does_not_mutate_raw_observations(self):
        rows, handles = p.inventory(self.required, self.distributions.values())
        bindings = [
            p.bind_file(self.cudnn, name, self.required[name], rows, handles)
            for name in ("nvidia-cudnn-cu12", "nvidia-cudnn-cu13")
        ]
        report = {
            "mappings": [{"path": str(self.cudnn), "owners": bindings}],
            "selected_metadata": {
                name: {"metadata_origin": str(dist._path)}
                for name, dist in self.distributions.items()
            },
        }
        original = copy.deepcopy(report)
        review = n.check_archived_mappings(report)
        self.assertEqual([x["observed"] for x in review[0]["owners"]], [True, False])
        self.assertEqual(report, original)


class BoundaryTests(unittest.TestCase):
    def test_exact_stage_order_and_all_native_failures_do_not_prevent_observation(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "output"
            calls = []

            def observe(stage, required, output, import_modules):
                calls.append((stage, import_modules))
                return {
                    "complete": True,
                    "image": {
                        path: {"text": value + "\n", "status": "ok"}
                        for path, value in zip(
                            p.IMAGE_FILES,
                            [r.ROOT["image_commit"], r.ROOT["image_build"]],
                            strict=True,
                        )
                    },
                }

            def native(*args, **kwargs):
                return {
                    "complete_observation": True,
                    "all_bindings_accepted": False,
                    "scope_valid": True,
                }

            with patch.object(r, "accept_modules", return_value={"valid": False}):
                first = n.execute_boundary(
                    {"packages": {}},
                    output,
                    "before-install",
                    observe=observe,
                    native=native,
                )
                last = n.execute_boundary(
                    {"packages": {}},
                    output,
                    "after-install",
                    observe=observe,
                    native=native,
                )
            self.assertTrue(
                first["complete_observation"] and last["complete_observation"]
            )
            self.assertEqual(
                calls,
                [
                    ("before-install", False),
                    ("post-install-pre-import", False),
                    ("post-import", True),
                ],
            )
            self.assertFalse(last["readiness_granted"])
            self.assertFalse(
                json.loads((output / "runtime-acceptance.json").read_text())["valid"]
            )

    def test_scope_refusal_prevents_import_and_final_guard_always_runs(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            guards = []

            def observe(stage, required, output, import_modules):
                self.assertFalse(import_modules)
                return {"complete": True, "image": {}}

            def native(*args, **kwargs):
                return {
                    "complete_observation": True,
                    "all_bindings_accepted": False,
                    "scope_valid": False,
                }

            result = n.execute_boundary(
                {"packages": {}},
                output,
                "after-install",
                observe=observe,
                native=native,
                guard=lambda: guards.append(True),
            )
            self.assertFalse(result["complete_observation"])
            self.assertEqual(len(guards), 2)
            self.assertIn("error", result)


if __name__ == "__main__":
    unittest.main()
