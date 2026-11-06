"""T048 integration fixtures for lifecycle, failures and bound receipt transfer."""

import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import test_v13_generated_launchers as fixtures
import v13_generated_runtime as runtime


def construct(case, signatures):
    active = case.backend.CudaDriver()
    active.launcher_cls = case.backend.CudaLauncher
    case.driver.driver._active = active
    case.driver.driver._default = active
    for signature in signatures:
        kernel = case.compiler.CompiledKernel()
        kernel.src = types.SimpleNamespace(
            signature=signature,
            constants={},
            fn=types.SimpleNamespace(arg_names=["first", "second"]),
        )
        kernel.metadata = types.SimpleNamespace(tensordesc_meta=None)
        kernel._run = None
        kernel.module = None
        kernel.function = None
        assert kernel.run is kernel.run


def fixture(root, mode="default", *, cache_record=None, prior=None):
    root = Path(root)
    root.mkdir(exist_ok=True)
    case = fixtures.LauncherFixture(root)
    cache_record = cache_record or runtime.create_cache(root)
    case.cache_root = Path(json.loads(cache_record.read_text())["identity"]["path"])
    case.modules["triton.runtime.cache"].root = case.cache_root
    observer = runtime.GeneratedRuntime(
        case.site,
        case.pins,
        root,
        cache_record,
        runtime.file_hash(cache_record),
        prior_receipts=prior,
        prior_sha=runtime.file_hash(prior) if prior else None,
        mode=mode,
        modules=case.modules,
    )
    return case, observer


def child(root, mode, cache_record, prior):
    case, observer = fixture(root, mode, cache_record=cache_record, prior=prior)
    os.environ["TRITON_CACHE_DIR"] = str(case.cache_root)
    observer.start()
    try:
        construct(case, [{(0,): "*fp16"}, {(0,): "*fp16"}, {(0,): "i32"}])
        report = observer.observe(
            case.bind_file,
            case.mappings(),
            require_utility=True,
            require_launchers=True,
        )
        assert report["accepted"], report
    finally:
        final = observer.finish()
    (Path(root) / "process-proof.json").write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "compiler_calls": len(case.build.compiler_calls),
                "loader_calls": len(case.build.loader_calls),
                "launchers": len(report["proof"]["launchers"]),
                "final": final["accepted"],
                "prior_transfer": report["prior_transfer"],
            }
        )
    )


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def start(self):
        case, observer = fixture(self.root)
        environment = patch.dict(os.environ, TRITON_CACHE_DIR=str(case.cache_root))
        environment.start()
        self.addCleanup(environment.stop)
        observer.start()
        self.addCleanup(
            lambda: observer.witness.stop() if observer.witness.installed else None
        )
        return case, observer

    def test_early_absence_and_required_construction(self):
        case, observer = self.start()
        report = observer.observe(case.bind_file, "")
        self.assertTrue(report["accepted"], report)
        self.assertTrue(report["absence_verified"])
        self.assertFalse(
            observer.observe(case.bind_file, "", require_utility=True)["accepted"]
        )
        self.assertTrue(observer.finish()["accepted"])
        self.assertIsNone(sys.getprofile())

    def test_multiple_instances_and_raw_finalization(self):
        case, observer = self.start()
        construct(case, [{(0,): "*fp16"}, {(0,): "*fp16"}, {(0,): "i32"}])
        report = observer.observe(
            case.bind_file, case.mappings(), require_launchers=True
        )
        self.assertTrue(report["accepted"], report)
        self.assertEqual(len(report["proof"]["launchers"]), 3)
        final = observer.finish()
        self.assertTrue(final["accepted"], final)
        transfer = json.loads((self.root / "generated-creations.json").read_text())
        self.assertEqual(len(transfer["creations"]), 3)
        self.assertEqual(
            transfer["journal_sha256"], runtime.file_hash(observer.witness.journal)
        )
        self.assertIsNone(sys.getprofile())

    def test_first_child_load_failure_keeps_successful_creation(self):
        case, observer = self.start()
        case.build.loader_failure = ImportError("artificial load failure")
        with self.assertRaises(ImportError):
            construct(case, [])
        with self.assertRaises(ValueError):
            observer.finish()
        transfer = json.loads((self.root / "generated-creations.json").read_text())
        final = json.loads((self.root / "generated-final.json").read_text())
        self.assertEqual(len(transfer["creations"]), 1)
        self.assertTrue(final["raw"]["restored"])
        self.assertTrue(final["raw"]["events"])
        self.assertIsNone(sys.getprofile())

    def test_utility_does_not_satisfy_required_launcher(self):
        case, observer = self.start()
        construct(case, [])
        self.assertTrue(observer.observe(case.bind_file, case.mappings())["accepted"])
        report = observer.observe(
            case.bind_file, case.mappings(), require_launchers=True
        )
        self.assertFalse(report["accepted"])
        observer.finish()

    def test_unknown_registry_before_construction_refuses(self):
        case, observer = self.start()
        case.modules["surprise"] = types.SimpleNamespace(
            __file__=str(case.cache_root / "surprise.so")
        )
        report = observer.observe(case.bind_file, "")
        self.assertFalse(report["accepted"])
        self.assertEqual(report["presence"]["cache_modules"], ["surprise"])
        observer.finish()

    def test_late_hook_substitution_and_extra_mapping_refuse(self):
        case, observer = self.start()
        construct(case, [{(0,): "i32"}])
        maps = case.mappings()
        extra = maps.splitlines()[0].replace(".so", "-unknown.so")
        self.assertFalse(
            observer.observe(case.bind_file, maps + "\n" + extra)["accepted"]
        )
        case.build.get_cache_manager = lambda key: None
        self.assertFalse(observer.observe(case.bind_file, maps)["accepted"])
        with self.assertRaises(ValueError):
            observer.finish()
        self.assertIsNone(sys.getprofile())

    def test_cache_record_drift_and_callback_replacement_refuse(self):
        case, observer = self.start()
        observer.cache_record.write_text("{}")
        self.assertFalse(observer.observe(case.bind_file, "")["accepted"])
        sys.setprofile(None)
        with self.assertRaises(ValueError):
            observer.finish()
        final = json.loads((self.root / "generated-final.json").read_text())
        self.assertTrue(final["raw"]["restored"])
        self.assertTrue(final["raw"]["errors"])
        self.assertIsNone(sys.getprofile())

    def test_cache_cannot_be_reused_for_another_pair(self):
        runtime.create_cache(self.root)
        with self.assertRaises(FileExistsError):
            runtime.create_cache(self.root)

    def test_distinct_process_cold_warm_and_stale_transfer(self):
        cache_record = runtime.create_cache(self.root)
        prior = None
        reports = []
        for mode in ("default", "strict"):
            output = self.root / mode
            result = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "child",
                    str(output),
                    mode,
                    str(cache_record),
                    str(prior) if prior else "",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            reports.append(json.loads((output / "process-proof.json").read_text()))
            prior = self.root / "default/generated-creations.json"
        self.assertNotEqual(reports[0]["pid"], reports[1]["pid"])
        self.assertEqual([row["compiler_calls"] for row in reports], [3, 0])
        self.assertEqual([row["loader_calls"] for row in reports], [4, 4])
        self.assertEqual(
            reports[1]["prior_transfer"]["sha256"], runtime.file_hash(prior)
        )
        transfer = json.loads(prior.read_text())
        Path(transfer["journal"]).write_text("changed")
        with self.assertRaises(ValueError):
            fixture(
                self.root / "stale", "strict", cache_record=cache_record, prior=prior
            )


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(
            Path(sys.argv[2]),
            sys.argv[3],
            Path(sys.argv[4]),
            Path(sys.argv[5]) if sys.argv[5] else None,
        )
    else:
        unittest.main()
