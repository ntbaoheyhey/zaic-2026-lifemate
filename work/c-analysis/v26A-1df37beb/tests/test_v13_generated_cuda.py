"""CPU construction and boundary fixtures with explicitly artificial native exports."""

import base64
import copy
import ctypes
import functools
import hashlib
import importlib.machinery
import os
import random
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_cuda_construction as construction
import v13_generated_cuda as generated


class MethodDefinition(ctypes.Structure):
    _fields_ = [
        ("name", ctypes.c_char_p),
        ("method", ctypes.c_void_p),
        ("flags", ctypes.c_int),
        ("doc", ctypes.c_char_p),
    ]


NATIVE_CALLBACK = ctypes.CFUNCTYPE(ctypes.py_object, ctypes.py_object, ctypes.py_object)
NATIVE_REFERENCES = []


def artificial_native_function(module, name, result=None):
    """Create a genuine CPython builtin with an artificial body and explicit owner."""
    callback = NATIVE_CALLBACK(lambda owner, argument: result)
    definition = MethodDefinition(
        name.encode(), ctypes.cast(callback, ctypes.c_void_p), 1, b"CPU fixture"
    )
    factory = ctypes.pythonapi.PyCFunction_NewEx
    factory.argtypes = [
        ctypes.POINTER(MethodDefinition),
        ctypes.py_object,
        ctypes.py_object,
    ]
    factory.restype = ctypes.py_object
    native_function = factory(ctypes.byref(definition), module, module.__name__)
    NATIVE_REFERENCES.append((callback, definition))
    return native_function


CACHE_SOURCE = """class FileCacheManager:
    def __init__(self, key, override=False, dump=False):
        self.key = key
        self.cache_dir = str(root / key)
        self.lock_path = str(root / key / "lock")
        Path(self.cache_dir).mkdir(parents=True, exist_ok=True)

    def get_file(self, filename):
        path = str(Path(self.cache_dir) / filename)
        return path if Path(path).exists() else None

    def put(self, data, filename, binary=True):
        path = Path(self.cache_dir) / filename
        temporary = path.with_suffix('.tmp')
        temporary.write_bytes(data)
        temporary.replace(path)
        return str(path)

def get_cache_manager(key):
    encoded = base64.b32encode(bytes.fromhex(key)).decode().rstrip('=')
    cls = FileCacheManager
    return cls(encoded)
"""

BUILD_SOURCE = """@functools.lru_cache()
def platform_key():
    return "artificial,CPU,64bit,fixture"

def _build(name, src, srcdir, library_dirs, include_dirs, libraries, ccflags):
    impl = knobs.build.impl
    cc_cmd = ['artificial-compiler', src]
    compiler_calls.append(cc_cmd)
    if compiler_failure is not None:
        raise compiler_failure
    so = str(Path(srcdir) / (name + '.so'))
    Path(so).write_bytes(b'artificial native bytes')
    return so

def _load_module_from_path(name, path):
    loader_calls.append(path)
    if warm_failure and len(loader_calls) == 1:
        raise ImportError('artificial failed warm load')
    if loader_failure is not None:
        raise loader_failure
    return native_loader(name, path)

def compile_module_from_src(src, name, library_dirs=None, include_dirs=None,
                            libraries=None, ccflags=None):
    key = hashlib.sha256((src + platform_key()).encode()).hexdigest()
    cache = get_cache_manager(key)
    suffix = '.so'
    cache_path = cache.get_file(name + suffix)
    if cache_path is not None:
        try:
            return _load_module_from_path(name, cache_path)
        except ImportError:
            pass
    with tempfile.TemporaryDirectory() as directory:
        src_path = str(Path(directory) / (name + '.c'))
        Path(src_path).write_text(src)
        so = _build(name, src_path, directory, library_dirs or [],
                    include_dirs or [], libraries or [], ccflags or [])
        cache_path = cache.put(Path(so).read_bytes(), name + suffix, binary=True)
    return _load_module_from_path(name, cache_path)
"""

BACKEND_SOURCE = """class CudaUtils:
    def __new__(cls):
        if not hasattr(cls, 'instance'):
            cls.instance = super().__new__(cls)
        return cls.instance

    def __init__(self):
        mod = compile_module_from_src(source, 'cuda_utils',
                                     library_dirs=[], include_dirs=[], libraries=[])
        global PyCUtensorMap
        PyCUtensorMap = mod.PyCUtensorMap
        self.load_binary = mod.load_binary
        self.get_device_properties = mod.get_device_properties
        self.cuOccupancyMaxActiveClusters = mod.cuOccupancyMaxActiveClusters
        self.set_printf_fifo_size = mod.set_printf_fifo_size
        self.fill_tma_descriptor = mod.fill_tma_descriptor

class CudaDriver:
    def __init__(self):
        self.utils = CudaUtils()
"""

DRIVER_SOURCE = """class DriverConfig:
    def __init__(self):
        self._active = None
        self._default = None

    @property
    def active(self):
        raise AssertionError('Observer accessed active property')

    @property
    def default(self):
        raise AssertionError('Observer accessed default property')
"""


class GeneratedFixture:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.site = self.root / "site"
        self.cache_root = self.root / "cache"
        self.modules = {}
        self.pins = {}
        self.sequence = 0
        source = "explicit artificial CUDA utility source"
        self.write_source("triton/backends/nvidia/driver.c", source)
        knobs = self.define(
            "triton/knobs.py",
            "",
            {
                "build": types.SimpleNamespace(impl=None),
                "cache": types.SimpleNamespace(manager_class=None),
            },
        )
        cache = self.define(
            "triton/runtime/cache.py",
            CACHE_SOURCE,
            {"Path": Path, "base64": base64, "root": self.cache_root, "knobs": knobs},
        )
        self.build = self.define(
            "triton/runtime/build.py",
            BUILD_SOURCE,
            {
                "Path": Path,
                "functools": functools,
                "tempfile": tempfile,
                "hashlib": hashlib,
                "native_loader": self.load_native,
                "get_cache_manager": cache.get_cache_manager,
                "knobs": knobs,
                "compiler_calls": [],
                "loader_calls": [],
                "compiler_failure": None,
                "loader_failure": None,
                "warm_failure": False,
            },
        )
        self.backend = self.define(
            "triton/backends/nvidia/driver.py",
            BACKEND_SOURCE,
            {
                "source": source,
                "compile_module_from_src": self.build.compile_module_from_src,
            },
        )
        self.driver = self.define("triton/runtime/driver.py", DRIVER_SOURCE, {})
        self.driver.driver = self.driver.DriverConfig()

    def write_source(self, member, source):
        path = self.site / member
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source)
        self.pins[member] = {
            "sha256": hashlib.sha256(source.encode()).hexdigest(),
            "bytes": len(source.encode()),
        }
        return path

    def define(self, member, source, values):
        path = self.write_source(member, source)
        name = member.removesuffix(".py").replace("/", ".")
        module = types.ModuleType(name)
        module.__file__ = str(path)
        module.__spec__ = importlib.machinery.ModuleSpec(name, None, origin=str(path))
        vars(module).update(values)
        exec(compile(source, str(path), "exec"), vars(module))  # noqa: S102
        self.modules[name] = module
        return module

    def load_native(self, name, path):
        module = types.ModuleType(name)
        loader = importlib.machinery.ExtensionFileLoader(name, path)
        module.__file__ = path
        module.__loader__ = loader
        module.__spec__ = importlib.machinery.ModuleSpec(name, loader, origin=path)
        for export in generated.FUNCTIONS:
            setattr(module, export, artificial_native_function(module, export))
        module.PyCUtensorMap = type(
            "PyCUtensorMap", (), {"__module__": "triton.backends.nvidia"}
        )
        self.modules[name] = module
        return module

    def run(self, repeat=False):
        self.sequence += 1
        self.build.platform_key.cache_clear()
        self.witness = construction.ConstructionWitness(
            self.site,
            self.pins,
            self.root / f"events-{self.sequence}.jsonl",
            modules=self.modules,
        )
        self.witness.start()
        try:
            active = self.backend.CudaDriver()
            self.driver.driver._active = active
            self.driver.driver._default = active
            if repeat:
                self.backend.CudaUtils()
        finally:
            self.witness.stop()

    def mappings(self):
        module = self.modules.get("cuda_utils")
        if module is None:
            return ""
        identity = construction.file_identity(module.__file__)
        device = f"{os.major(identity['device']):x}:{os.minor(identity['device']):x}"
        return f"1000-2000 r-xp 0000 {device} {identity['inode']} {module.__file__}\n"

    def bind_file(self, path):
        return {"valid": True, "owners": [{"distribution": "triton"}]}

    def observe(self, *, prior_creations=(), maps=None):
        return generated.observe(
            self.witness,
            self.cache_root,
            self.mappings() if maps is None else maps,
            self.bind_file,
            prior_creations=prior_creations,
        )


class GeneratedCudaTests(unittest.TestCase):
    def fixture(self, **run_options):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        fixture = GeneratedFixture(directory.name)
        fixture.run(**run_options)
        return fixture

    def assert_refused(self, fixture, **options):
        report = fixture.observe(**options)
        self.assertFalse(report["accepted"], report)
        self.assertIn("raw", report["module"])
        self.assertTrue(report["sources"])
        self.assertIn("rows", report["mappings"])
        return report

    def test_cold_and_repeated_warm_normal_entrypoint(self):
        for repeat in (False, True):
            with self.subTest(repeat=repeat):
                fixture = self.fixture(repeat=repeat)
                state = random.getstate()
                modules = dict(sys.modules)
                report = fixture.observe()
                self.assertTrue(report["accepted"], report)
                self.assertEqual(len(report["construction"]["creations"]), 1)
                self.assertEqual(len(report["driver"]["constructions"]), 1 + repeat)
                self.assertEqual(random.getstate(), state)
                self.assertEqual(sys.modules, modules)
                self.assertIsNone(sys.getprofile())

    def test_warm_cross_child_requires_exact_creation(self):
        fixture = self.fixture()
        creations = fixture.observe()["construction"]["creations"]
        fixture.run()
        self.assert_refused(fixture)
        self.assertTrue(fixture.observe(prior_creations=creations)["accepted"])
        for field in ("sha256", "bytes", "inode", "device", "resolved_path"):
            altered = copy.deepcopy(creations)
            altered[0]["file"][field] = "changed"
            with self.subTest(field=field):
                self.assert_refused(fixture, prior_creations=altered)

    def test_failed_warm_load_rebuild_requires_prior_creation(self):
        fixture = self.fixture()
        creations = fixture.observe()["construction"]["creations"]
        fixture.build.loader_calls.clear()
        fixture.build.warm_failure = True
        fixture.run()
        self.assert_refused(fixture)
        report = fixture.observe(prior_creations=creations)
        self.assertTrue(report["accepted"], report)
        self.assertEqual(len(report["construction"]["creations"]), 2)

    def test_export_and_singleton_substitutions_refuse(self):
        for export in (*generated.FUNCTIONS, "PyCUtensorMap", "singleton", "active"):
            with self.subTest(export=export):
                fixture = self.fixture()
                if export in generated.FUNCTIONS:
                    setattr(fixture.backend.CudaUtils.instance, export, object())
                elif export == "PyCUtensorMap":
                    fixture.backend.PyCUtensorMap = type("Replacement", (), {})
                elif export == "singleton":
                    fixture.backend.CudaUtils.instance = object()
                else:
                    fixture.driver.driver._active = object()
                self.assert_refused(fixture)

    def test_module_loader_and_origin_substitutions_refuse(self):
        for field in ("registry", "name", "origin", "loader", "loader_path"):
            with self.subTest(field=field):
                fixture = self.fixture()
                module = fixture.modules["cuda_utils"]
                maps = fixture.mappings()
                if field == "registry":
                    fixture.modules["cuda_utils"] = types.ModuleType("cuda_utils")
                elif field == "name":
                    module.__name__ = "replacement"
                elif field == "origin":
                    module.__spec__.origin += ".changed"
                elif field == "loader":
                    module.__loader__ = object()
                else:
                    module.__loader__.path += ".changed"
                self.assert_refused(fixture, maps=maps)

    def test_mapping_missing_extra_deleted_and_inode_drift_refuse(self):
        fixture = self.fixture()
        original = fixture.mappings()
        variants = ["", original.rstrip() + " (deleted)\n"]
        fields = original.split(maxsplit=5)
        fields[4] = str(int(fields[4]) + 1)
        variants.append(" ".join(fields))
        variants.append(original + original.replace("cuda_utils.so", "unknown.so"))
        for maps in variants:
            with self.subTest(maps=maps):
                self.assert_refused(fixture, maps=maps)

    def test_file_replacement_and_source_drift_refuse(self):
        for change in ("file_bytes", "inode", "source"):
            with self.subTest(change=change):
                fixture = self.fixture()
                maps = fixture.mappings()
                path = Path(fixture.modules["cuda_utils"].__file__)
                if change == "source":
                    path = fixture.site / "triton/runtime/build.py"
                    path.write_text(path.read_text() + "\n")
                elif change == "file_bytes":
                    path.write_bytes(b"changed bytes")
                else:
                    replacement = path.with_suffix(".replacement")
                    replacement.write_bytes(path.read_bytes())
                    replacement.replace(path)
                self.assert_refused(fixture, maps=maps)

    def test_build_or_loader_failure_preserves_exception_and_creation(self):
        for kind in ("compiler_failure", "loader_failure"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                fixture = GeneratedFixture(directory)
                error = RuntimeError("explicit injected failure")
                setattr(fixture.build, kind, error)
                with self.assertRaises(RuntimeError) as caught:
                    fixture.run()
                self.assertIs(caught.exception, error)
                report = self.assert_refused(fixture)
                self.assertEqual(
                    len(report["construction"]["creations"]),
                    int(kind == "loader_failure"),
                )
                self.assertIsNone(sys.getprofile())

    def test_wrong_hook_platform_parent_and_missing_events_refuse(self):
        for change in ("hook", "platform", "parent", "build_impl", "missing_build"):
            with self.subTest(change=change):
                fixture = self.fixture()
                witness = fixture.witness
                call = next(
                    row
                    for row in witness.events
                    if row["event"] == "call"
                    and row["function"] == "compile_module_from_src"
                )
                if change == "hook":
                    witness.live[call["index"]]["hooks"]["_build"] = object()
                elif change == "build_impl":
                    witness.live[call["index"]]["build_impl"] = object()
                elif change == "platform":
                    row = next(
                        row
                        for row in witness.events
                        if row["event"] == "return"
                        and row["function"] == "platform_key"
                    )
                    row["result"] = "wrong platform"
                elif change == "parent":
                    call["parent_call"] = 0
                else:
                    row = next(
                        row
                        for row in witness.events
                        if row["event"] == "return" and row["function"] == "_build"
                    )
                    row["accepted"] = False
                self.assert_refused(fixture)

    def test_observer_failure_preserves_original_construction(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GeneratedFixture(directory)
            with patch.object(
                construction.ConstructionWitness,
                "bind_frame",
                side_effect=ValueError("observer failed"),
            ):
                fixture.run()
            self.assertIn("cuda_utils", fixture.modules)
            self.assert_refused(fixture)
            self.assertTrue(fixture.witness.errors)

    def test_late_build_cache_and_backend_hook_substitutions_refuse(self):
        for name in ("cache_alias", "build_impl", "manager_class", "compile_alias"):
            with self.subTest(name=name):
                fixture = self.fixture()
                knobs = fixture.modules["triton.knobs"]
                if name == "cache_alias":
                    fixture.build.get_cache_manager = object()
                elif name == "build_impl":
                    knobs.build.impl = object()
                elif name == "manager_class":
                    knobs.cache.manager_class = object()
                else:
                    fixture.backend.compile_module_from_src = object()
                report = self.assert_refused(fixture)
                hooks = report["construction"]["constructions"][0]["hooks"]
                self.assertIn("current_knob_state", hooks)
                self.assertIn("current_backend_compile", hooks)

    def test_late_cache_descriptor_is_observed_without_calling_it(self):
        fixture = self.fixture()
        calls = []

        class Replacement:
            @property
            def manager_class(self):
                calls.append("descriptor")
                raise AssertionError("Replacement descriptor was invoked")

        fixture.modules["triton.knobs"].cache = Replacement()
        self.assert_refused(fixture)
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
