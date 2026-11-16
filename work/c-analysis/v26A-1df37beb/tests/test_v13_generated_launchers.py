"""CPU fixtures for repeated launcher names, native bindings and lazy owners."""

import os
import random
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import test_v13_generated_cuda as inherited
import v13_cuda_construction as construction
import v13_generated_launchers as generated
import v13_launcher_construction as launcher

LAUNCHER_SOURCE = """
def make_launcher(constants, signature, tensordesc_meta):
    return str(list(signature.items())) + str(tensordesc_meta)

def wrap_handle_tensordesc(launcher, signature, tensordesc_meta):
    tensordesc_indices = {i for i, value in enumerate(signature.values())
                         if value.startswith('tensordesc')}
    if not tensordesc_indices:
        return launcher
    if not tensordesc_meta:
        tensordesc_meta = [None] * len(tensordesc_indices)
    def inner(*args):
        return launcher(tensordesc_indices, tensordesc_meta)
    return inner

class CudaLauncher:
    def __init__(self, src, metadata):
        constants = {(src.fn.arg_names.index(key),) if isinstance(key, str) else key: value
                     for key, value in src.constants.items()}
        signature = dict(src.signature)
        tensordesc_meta = metadata.tensordesc_meta
        src = make_launcher(constants, signature, tensordesc_meta)
        mod = compile_module_from_src(src, '__triton_launcher',
                                     library_dirs=[], include_dirs=[], libraries=[])
        self.launch = wrap_handle_tensordesc(mod.launch, signature, tensordesc_meta)
"""

COMPILER_SOURCE = """class CompiledKernel:
    def _init_handles(self):
        self._run = driver._active.launcher_cls(self.src, self.metadata)
        self.module = 'artificial-device-module'
        self.function = 'artificial-device-function'

    @property
    def run(self):
        if self._run is None:
            self._init_handles()
        return self._run
"""


class LauncherFixture(inherited.GeneratedFixture):
    def __init__(self, root):
        self.loaded = []
        super().__init__(root)
        self.backend = self.define(
            launcher.DRIVER_MEMBER,
            inherited.BACKEND_SOURCE + LAUNCHER_SOURCE,
            {
                "source": "explicit artificial CUDA utility source",
                "compile_module_from_src": self.build.compile_module_from_src,
            },
        )
        self.compiler = self.define(
            launcher.COMPILER_MEMBER, COMPILER_SOURCE, {"driver": self.driver.driver}
        )
        self.define("triton/runtime/jit.py", "", {})

    def load_native(self, name, path):
        module = super().load_native(name, path)
        if name == launcher.NAME:
            module.launch = inherited.artificial_native_function(module, "launch")
        self.loaded.append(module)
        return module

    def run(self, *, signatures=None, constants=None):
        self.sequence += 1
        self.build.platform_key.cache_clear()
        self.witness = launcher.LauncherWitness(
            self.site,
            self.pins,
            self.root / f"events-{self.sequence}.jsonl",
            modules=self.modules,
        )
        self.kernels = []
        self.witness.start()
        try:
            active = self.backend.CudaDriver()
            active.launcher_cls = self.backend.CudaLauncher
            self.driver.driver._active = active
            self.driver.driver._default = active
            for signature in signatures or [{(0,): "*fp16"}]:
                kernel = self.compiler.CompiledKernel()
                kernel.src = types.SimpleNamespace(
                    signature=signature,
                    constants=constants or {},
                    fn=types.SimpleNamespace(arg_names=["first", "second"]),
                )
                kernel.metadata = types.SimpleNamespace(tensordesc_meta=None)
                kernel._run = None
                kernel.module = None
                kernel.function = None
                self.kernels.append(kernel)
                first = kernel.run
                assert kernel.run is first
        finally:
            self.witness.stop()

    def mappings(self):
        rows = []
        for path in sorted({module.__file__ for module in self.loaded}):
            identity = construction.file_identity(path)
            device = (
                f"{os.major(identity['device']):x}:{os.minor(identity['device']):x}"
            )
            rows.append(f"1000-2000 r-xp 0000 {device} {identity['inode']} {path}")
        return "\n".join(rows)

    def observe(self, *, prior_creations=(), maps=None):
        return generated.observe(
            self.witness,
            self.cache_root,
            self.mappings() if maps is None else maps,
            self.bind_file,
            prior_creations=prior_creations,
        )


class GeneratedLauncherTests(unittest.TestCase):
    def fixture(self, **arguments):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        case = LauncherFixture(temporary.name)
        case.run(**arguments)
        return case

    def test_multiple_instances_same_name_repeated_source_and_descriptor(self):
        case = self.fixture(
            signatures=[
                {(0,): "*fp16"},
                {(0,): "*fp16"},
                {(0,): "i32"},
                {(0,): "tensordesc<fp16[16,16]>"},
            ]
        )
        report = case.observe()
        self.assertTrue(report["accepted"], report)
        self.assertEqual(len(report["launchers"]), 4)
        self.assertEqual(len(report["construction"]["creations"]), 4)
        self.assertEqual(len({id(kernel._run) for kernel in case.kernels}), 4)
        self.assertTrue(all(row["kernel"]["run_same"] for row in report["launchers"]))

    def test_warm_pair_receipts_are_required(self):
        case = self.fixture()
        prior = case.observe()["construction"]["creations"]
        case.run()
        self.assertFalse(case.observe()["accepted"])
        report = case.observe(prior_creations=prior)
        self.assertTrue(report["accepted"], report)

    def test_launcher_failed_warm_load_rebuild_keeps_ordered_receipts(self):
        case = self.fixture()
        prior = case.observe()["construction"]["creations"]
        original_loader = case.build.native_loader
        attempts = []

        def load_native(name, path):
            if name == launcher.NAME:
                attempts.append(path)
                if len(attempts) == 1:
                    raise ImportError("artificial launcher warm load failure")
            return original_loader(name, path)

        case.build.native_loader = load_native
        case.run()
        self.assertFalse(case.observe()["accepted"])
        report = case.observe(prior_creations=prior)
        self.assertTrue(report["accepted"], report)
        self.assertEqual(len(attempts), 2)
        self.assertEqual(len(report["construction"]["creations"]), 3)

    def test_wrong_parent_missing_creation_and_additional_mapping_refuse(self):
        for mode in ("parent", "creation", "mapping"):
            with self.subTest(mode=mode):
                case = self.fixture()
                maps = case.mappings()
                call = next(
                    event
                    for event in case.witness.events
                    if event["event"] == "call"
                    and event["function"] == "compile_module_from_src"
                    and event["locals"]["name"] == launcher.NAME
                )
                if mode == "parent":
                    call["parent_call"] = 0
                elif mode == "creation":
                    returned = next(
                        event
                        for event in case.witness.events[call["index"] :]
                        if event["event"] == "return"
                        and event["function"] == "FileCacheManager.put"
                    )
                    returned["accepted"] = False
                else:
                    row = next(
                        line for line in maps.splitlines() if launcher.NAME in line
                    )
                    maps += "\n" + row.replace(launcher.NAME, "unknown_generated")
                self.assertFalse(case.observe(maps=maps)["accepted"])

    def test_live_generator_wrapper_and_source_metadata_changes_refuse(self):
        for mode in (
            "generator",
            "wrapper",
            "signature",
            "constants",
            "argument_names",
        ):
            with self.subTest(mode=mode):
                case = self.fixture()
                if mode == "generator":
                    case.backend.make_launcher = lambda *args: "replacement"
                elif mode == "wrapper":
                    case.backend.wrap_handle_tensordesc = lambda *args: None
                elif mode == "signature":
                    case.kernels[0].src.signature[(0,)] = "i64"
                elif mode == "constants":
                    case.kernels[0].src.constants["first"] = 42
                else:
                    case.kernels[0].src.fn.arg_names.reverse()
                self.assertFalse(case.observe()["accepted"])

    def test_boundary_preserves_rng_imports_and_callbacks(self):
        case = self.fixture()
        rng = random.getstate()
        modules = dict(sys.modules)
        paths = list(sys.path)
        report = case.observe()
        self.assertTrue(report["accepted"], report)
        self.assertEqual(random.getstate(), rng)
        self.assertEqual(sys.modules, modules)
        self.assertEqual(sys.path, paths)
        self.assertIsNone(sys.getprofile())

    def test_descriptor_closure_substitutions_refuse(self):
        for name in ("launcher", "tensordesc_indices", "tensordesc_meta"):
            with self.subTest(name=name):
                case = self.fixture(signatures=[{(0,): "tensordesc<fp16[16,16]>"}])
                function = case.kernels[0]._run.launch
                cells = dict(
                    zip(
                        function.__code__.co_freevars, function.__closure__, strict=True
                    )
                )
                cells[name].cell_contents = (
                    {9} if name == "tensordesc_indices" else None
                )
                self.assertFalse(case.observe()["accepted"])

    def test_kernel_instance_and_native_export_substitutions_refuse(self):
        for name in (
            "kernel_run",
            "native",
            "launcher_class",
            "source",
            "metadata",
            "handles",
        ):
            with self.subTest(name=name):
                case = self.fixture()
                kernel = case.kernels[0]
                if name == "kernel_run":
                    kernel._run = object()
                elif name == "native":
                    kernel._run.launch = object()
                elif name == "launcher_class":
                    case.driver.driver._active.launcher_cls = object()
                elif name == "source":
                    kernel.src = object()
                elif name == "metadata":
                    kernel.metadata = object()
                else:
                    kernel.function = None
                self.assertFalse(case.observe()["accepted"])

    def test_registry_absence_is_recorded_and_foreign_replacement_refuses(self):
        case = self.fixture()
        module = case.modules.pop(launcher.NAME)
        report = case.observe()
        self.assertTrue(report["accepted"], report)
        self.assertIn({"name": launcher.NAME, "present": False}, report["registry"])
        case.modules[launcher.NAME] = types.ModuleType(launcher.NAME)
        self.assertFalse(case.observe()["accepted"])
        case.modules[launcher.NAME] = module
        unknown = types.ModuleType("unknown_generated")
        unknown.__file__ = module.__file__
        case.modules["unknown_generated"] = unknown
        self.assertFalse(case.observe()["accepted"])

    def test_missing_mapping_late_source_and_file_replacement_refuse(self):
        for mode in ("mapping", "source", "replacement"):
            with self.subTest(mode=mode):
                case = self.fixture()
                maps = case.mappings()
                if mode == "mapping":
                    maps = "\n".join(maps.splitlines()[:1])
                elif mode == "source":
                    path = case.site / launcher.COMPILER_MEMBER
                    path.write_text(path.read_text() + "\n")
                else:
                    path = Path(case.modules[launcher.NAME].__file__)
                    other = path.with_suffix(".replacement")
                    other.write_bytes(path.read_bytes())
                    other.replace(path)
                self.assertFalse(case.observe(maps=maps)["accepted"])

    def test_original_constant_objects_and_typed_order_are_retained(self):
        value = object()
        case = self.fixture(constants={"first": value})
        report = case.observe()
        self.assertTrue(report["accepted"], report)
        calls = [
            row
            for row in case.witness.events
            if row["function"] == "CudaLauncher.__init__" and row["event"] == "call"
        ]
        captured = calls[0]["launcher"]["source"]["constants"]["entries"]
        self.assertEqual(captured[0][1]["identity"]["object_id"], id(value))
        self.assertNotEqual(launcher.typed_value([1]), launcher.typed_value((1,)))
        self.assertNotEqual(
            launcher.typed_value({"a": 1, "b": 2}),
            launcher.typed_value({"b": 2, "a": 1}),
        )
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            launcher.typed_value(value)

    def test_launcher_failure_preserves_exception_and_partial_ledger(self):
        for mode in ("compiler", "loader", "observer"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                case = LauncherFixture(directory)
                injected = RuntimeError("launcher-only injected error")
                original_loader = case.load_native

                def load_native(
                    name,
                    path,
                    mode=mode,
                    injected=injected,
                    original_loader=original_loader,
                ):
                    if name == launcher.NAME and mode == "loader":
                        raise injected
                    return original_loader(name, path)

                original_capture = launcher.LauncherWitness.capture_launcher

                def capture(
                    witness,
                    record,
                    mode=mode,
                    injected=injected,
                    original_capture=original_capture,
                    case=case,
                ):
                    if mode == "observer":
                        raise injected
                    original_capture(witness, record)
                    if (
                        record["function"] == "CudaLauncher.__init__"
                        and mode == "compiler"
                    ):
                        case.build.compiler_failure = injected

                case.build.native_loader = load_native
                with patch.object(
                    launcher.LauncherWitness, "capture_launcher", capture
                ):
                    if mode == "observer":
                        case.run()
                    else:
                        with self.assertRaises(RuntimeError) as caught:
                            case.run()
                        self.assertIs(caught.exception, injected)
                report = case.observe()
                self.assertFalse(report["accepted"])
                self.assertTrue(report["construction"]["constructions"])
                self.assertIsNone(sys.getprofile())


if __name__ == "__main__":
    unittest.main()
