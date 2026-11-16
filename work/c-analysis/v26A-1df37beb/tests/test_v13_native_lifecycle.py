"""Real CPU extension reloads preserve old callable provenance and behavior."""

from __future__ import annotations

import ast
import copy
import ctypes
import importlib.util
import json
import os
import subprocess
import sys
import sysconfig
import tempfile
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v13_cuda_construction as construction
import v13_generated_cuda as utility
import v13_native_lifecycle as lifecycle

LOADER = """
def _load_module_from_path(name: str, path: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if not spec or not spec.loader:
        raise RuntimeError(f"Failed to load newly compiled {name} from {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
"""
WRAPPER = """
def make_tensordesc_arg(arg, metadata):
    return [arg.base, *arg.shape, *arg.strides]

def wrap_handle_tensordesc(launcher, signature, tensordesc_meta):
    if not any(isinstance(sig, str) and sig.startswith('tensordesc') for sig in signature.values()):
        return launcher
    tensordesc_indices = {i for i, sig in enumerate(signature.values()) if isinstance(sig, str) and sig.startswith('tensordesc')}
    if not tensordesc_meta:
        tensordesc_meta = [None] * len(tensordesc_indices)
    def inner(*args):
        final_args = list(args[:_BASE_ARGS_FORMAT_LEN])
        tensordesc_idx = 0
        for i, arg in enumerate(args[_BASE_ARGS_FORMAT_LEN:]):
            if i in tensordesc_indices:
                final_args.extend(make_tensordesc_arg(arg, tensordesc_meta[tensordesc_idx]))
                tensordesc_idx += 1
            else:
                final_args.append(arg)
        return launcher(*final_args)
    return inner
"""


def build(root, name, value):
    root.mkdir(parents=True, exist_ok=True)
    target = root / (name + sysconfig.get_config_var("EXT_SUFFIX"))
    if target.exists():
        return target, False
    names = utility.FUNCTIONS if name == utility.NAME else ["launch"]
    methods = ",".join('{"' + label + '", run, METH_VARARGS, NULL}' for label in names)
    tensor = ""
    tensor_init = ""
    if name == utility.NAME:
        tensor = """static PyTypeObject tensor_type = {PyVarObject_HEAD_INIT(NULL, 0)
.tp_name="triton.backends.nvidia.PyCUtensorMap", .tp_basicsize=sizeof(PyObject),
.tp_flags=Py_TPFLAGS_DEFAULT, .tp_new=PyType_GenericNew};"""
        tensor_init = """if (PyType_Ready(&tensor_type) < 0) return NULL;
Py_INCREF(&tensor_type); PyModule_AddObject(module, "PyCUtensorMap", (PyObject *)&tensor_type);"""
    source = root / (name + ".c")
    source.write_text(f'''#include <Python.h>
static PyObject *run(PyObject *self, PyObject *args) {{ return Py_BuildValue("(iO)", {value}, args); }}
static PyMethodDef methods[] = {{{methods}, {{NULL, NULL, 0, NULL}}}};
{tensor}
static struct PyModuleDef definition = {{PyModuleDef_HEAD_INIT, "{name}", NULL, -1, methods}};
PyMODINIT_FUNC PyInit_{name}(void) {{
PyObject *module = PyModule_Create(&definition); if (module == NULL) return NULL;
{tensor_init}
return module;
}}
''')
    flags = (
        ["-bundle", "-undefined", "dynamic_lookup"]
        if sys.platform == "darwin"
        else ["-shared", "-fPIC"]
    )
    command = [
        "cc",
        *flags,
        "-I" + sysconfig.get_path("include"),
        str(source),
        "-o",
        str(target),
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    (root / (name + "-build.json")).write_text(
        json.dumps(
            {"command": command, "stdout": result.stdout, "stderr": result.stderr}
        )
    )
    return target.resolve(), True


def source_functions(root, selected=None):
    namespace = {
        "importlib": importlib,
        "ModuleType": types.ModuleType,
        "_BASE_ARGS_FORMAT_LEN": 2,
    }
    specifications = [
        ("build.py", LOADER, ["_load_module_from_path"]),
        ("driver.py", WRAPPER, ["wrap_handle_tensordesc", "make_tensordesc_arg"]),
    ]
    pins = {}
    for member, fallback, functions in specifications:
        path = root / member
        source = fallback
        if selected:
            suffix = (
                "triton/runtime/build.py"
                if member == "build.py"
                else "triton/backends/nvidia/driver.py"
            )
            source = (selected / suffix).read_text()
        path.write_text(source)
        tree = ast.parse(source)
        nodes = [node for node in tree.body if getattr(node, "name", None) in functions]
        if selected and member == "driver.py":
            constants = [
                node
                for node in tree.body
                if isinstance(node, ast.Assign)
                and any(
                    isinstance(target, ast.Name)
                    and target.id in ("_BASE_ARGS_FORMAT", "_BASE_ARGS_FORMAT_LEN")
                    for target in node.targets
                )
            ]
            exec(  # noqa: S102 - compile the pinned selected source bodies
                compile(ast.Module(body=constants, type_ignores=[]), str(path), "exec"),
                namespace,
            )
        assert len(nodes) == len(functions)
        exec(  # noqa: S102 - compile the pinned selected source bodies
            compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"),
            namespace,
        )
        pins[str(path)] = construction.file_identity(path)
    functions = {
        name: namespace[name]
        for name in (
            "_load_module_from_path",
            "wrap_handle_tensordesc",
            "make_tensordesc_arg",
        )
    }
    bindings = {
        "wrap_handle_tensordesc": {
            name: namespace[name]
            for name in ("make_tensordesc_arg", "_BASE_ARGS_FORMAT_LEN")
        }
    }
    return functions, pins, bindings


def mappings(root):
    if sys.platform == "darwin":
        library = ctypes.CDLL(None)
        count = library._dyld_image_count
        count.restype = ctypes.c_uint32
        get_name = library._dyld_get_image_name
        get_name.argtypes = [ctypes.c_uint32]
        get_name.restype = ctypes.c_char_p
        paths = [Path(get_name(i).decode()).resolve() for i in range(count())]
        origin = "actual-darwin-dyld-image-table-with-current-file-stat"
    else:
        paths = []
        for line in Path("/proc/self/maps").read_text().splitlines():
            fields = line.split(maxsplit=5)
            if len(fields) == 6 and "x" in fields[1] and fields[5].startswith("/"):
                paths.append(Path(fields[5].removesuffix(" (deleted)")).resolve())
        origin = "actual-linux-executable-path-census-with-current-file-stat"
    result = []
    for path in sorted(set(paths)):
        if path.is_relative_to(root.resolve()) and path.suffix == ".so":
            info = path.stat()
            result.append(
                {
                    "path": str(path),
                    "resolved_path": str(path),
                    "device": info.st_dev,
                    "inode": info.st_ino,
                    "deleted": False,
                    "origin": origin,
                }
            )
    return result


def run_case(root, observed=True, selected=None, mutations=False):
    root.mkdir(parents=True, exist_ok=True)
    functions, pins, bindings = source_functions(root, selected)
    ledger = lifecycle.NativeLedger(
        sys.modules, functions, pins, globals_bindings=bindings
    )
    codes = {
        functions[name].__code__
        for name in ("_load_module_from_path", "wrap_handle_tensordesc")
    }
    errors = []

    def profile(frame, event, arg):
        if event == "return" and frame.f_code in codes:
            try:
                ledger.observe_return(frame, arg)
            except Exception as error:  # noqa: BLE001 - preserve caller behavior and evidence
                errors.append(str(error))

    assert sys.getprofile() is None
    sequence = ["A", "B", "A", "B", "A", "rebuild"]
    built = 0
    files = {}
    for variant, value in [("A", 1), ("B", 2), ("rebuild", 3)]:
        for name in ("__triton_launcher", "cuda_utils"):
            path, created = build(root / "cache" / variant, name, value)
            files[variant, name] = path
            built += created
    saved = []
    prefix = tuple(
        range(functions["wrap_handle_tensordesc"].__globals__["_BASE_ARGS_FORMAT_LEN"])
    )
    values = []
    if observed:
        sys.setprofile(profile)
    try:
        for variant in sequence:
            for name in ("cuda_utils", "__triton_launcher"):
                module = functions["_load_module_from_path"](
                    name, str(files[variant, name])
                )
                if name == "cuda_utils":
                    values.append(module.load_binary("cpu"))
                    continue
                native = module.launch
                direct = functions["wrap_handle_tensordesc"](
                    native, {(0,): "*fp16"}, None
                )
                descriptor = functions["wrap_handle_tensordesc"](
                    native, {(0,): "tensordesc<fp32[4]>"}, None
                )
                arg = types.SimpleNamespace(
                    base=11, shape=(2, 4), strides=(4, 1), padding="zero"
                )
                saved.append((native, direct, descriptor, arg))
                values.append((direct(17), descriptor(*prefix, arg)))
        retained_values = [
            (native(19), direct(23), desc(*prefix, arg))
            for native, direct, desc, arg in saved
        ]
    finally:
        if observed:
            sys.setprofile(None)
    assert not errors, errors
    report = {
        "observed": observed,
        "values": values,
        "retained_values": retained_values,
        "built": built,
        "pid": os.getpid(),
        "python": sys.version,
        "platform": sys.platform,
        "source_pins": pins,
        "source_scope": "selected release bodies"
        if selected
        else "synthetic wrapper and exact loader shape",
    }
    if observed:
        mapped = mappings(root)
        report["lifecycle"] = ledger.verify(mapped)
        if mutations:
            report["mutations"] = live_mutations(ledger, mapped, functions, root)
            report["malformed"] = malformed(report["lifecycle"])
    return report


def live_mutations(ledger, mapped, functions, root):
    refused = []

    def check(name, change, restore):
        change()
        try:
            try:
                ledger.verify(mapped)
            except (ValueError, FileNotFoundError) as error:
                refused.append({"name": name, "error": str(error)})
            else:
                raise AssertionError("Accepted live mutation: " + name)
        finally:
            restore()
        ledger.verify(mapped)

    first = ledger.live_loads[1]["exports"]["launch"]
    other = ledger.live_loads[3]["exports"]["launch"]
    module = ledger.live_loads[-1]["module"]
    original = module.launch
    check(
        "current-export",
        lambda: setattr(module, "launch", first),
        lambda: setattr(module, "launch", original),
    )
    check(
        "extra-export",
        lambda: setattr(module, "extra_native", first),
        lambda: delattr(module, "extra_native"),
    )
    loader = functions["_load_module_from_path"]
    original_code = loader.__code__
    check(
        "source-code",
        lambda: setattr(loader, "__code__", (lambda: None).__code__),
        lambda: setattr(loader, "__code__", original_code),
    )
    original_file = module.__file__
    check(
        "module-file",
        lambda: setattr(module, "__file__", "wrong"),
        lambda: setattr(module, "__file__", original_file),
    )
    name = "__triton_launcher"
    original_registry = sys.modules[name]
    check(
        "registry-identity",
        lambda: sys.modules.__setitem__(name, types.ModuleType(name)),
        lambda: sys.modules.__setitem__(name, original_registry),
    )
    check(
        "registry-missing",
        lambda: sys.modules.pop(name),
        lambda: sys.modules.__setitem__(name, original_registry),
    )
    native_module = first.__module__
    check(
        "native-module",
        lambda: setattr(first, "__module__", "wrong"),
        lambda: setattr(first, "__module__", native_module),
    )
    wrapper, native, _signature, _metadata = ledger.live_retained[1]
    cells = dict(zip(wrapper.__code__.co_freevars, wrapper.__closure__, strict=True))
    cell = cells["launcher"]
    check(
        "closure-native",
        lambda: setattr(cell, "cell_contents", other),
        lambda: setattr(cell, "cell_contents", native),
    )
    index_cell = cells["tensordesc_indices"]
    indices = index_cell.cell_contents
    check(
        "descriptor-indices",
        lambda: setattr(index_cell, "cell_contents", {99}),
        lambda: setattr(index_cell, "cell_contents", indices),
    )
    meta_cell = cells["tensordesc_meta"]
    old_meta = meta_cell.cell_contents
    check(
        "descriptor-metadata",
        lambda: setattr(meta_cell, "cell_contents", ["wrong"]),
        lambda: setattr(meta_cell, "cell_contents", old_meta),
    )
    namespace = functions["wrap_handle_tensordesc"].__globals__
    helper = namespace["make_tensordesc_arg"]
    check(
        "global-helper",
        lambda: namespace.__setitem__("make_tensordesc_arg", lambda *args: []),
        lambda: namespace.__setitem__("make_tensordesc_arg", helper),
    )
    path = Path(next(iter(ledger.source_pins)))
    original_bytes = path.read_bytes()
    check(
        "source-bytes",
        lambda: path.write_bytes(original_bytes + b"\n"),
        lambda: path.write_bytes(original_bytes),
    )
    file = Path(ledger.loads[0]["file"]["path"])
    parked = file.with_suffix(".preserved")
    check(
        "deleted-native-file", lambda: file.rename(parked), lambda: parked.rename(file)
    )

    def replace_file():
        file.rename(parked)
        file.write_bytes(parked.read_bytes())

    def restore_file():
        file.unlink()
        parked.rename(file)

    check("changed-native-inode", replace_file, restore_file)
    record = ledger.live_retained[0]
    check(
        "uncaptured-retained",
        lambda: ledger.live_retained.__setitem__(
            0, (other, other, record[2], record[3])
        ),
        lambda: ledger.live_retained.__setitem__(0, record),
    )
    for name, change in [
        ("missing-mapping", lambda rows: rows.pop()),
        (
            "extra-mapping",
            lambda rows: rows.append(
                dict(rows[0], path="/extra.so", resolved_path="/extra.so")
            ),
        ),
        ("deleted-mapping", lambda rows: rows[0].__setitem__("deleted", True)),
        ("mapping-inode", lambda rows: rows[0].__setitem__("inode", -1)),
    ]:
        original_rows = copy.deepcopy(mapped)
        check(
            name,
            lambda change=change: change(mapped),
            lambda rows=original_rows: mapped.__setitem__(slice(None), rows),
        )
    return refused


def malformed(original):
    mutations = [
        ("rejected-report", lambda r: r.__setitem__("accepted", False)),
        (
            "descriptor-indices",
            lambda r: r["retained"][1]["wrapper"].__setitem__("indices", [99]),
        ),
        (
            "descriptor-code",
            lambda r: r["retained"][1]["wrapper"].__setitem__("code_id", -1),
        ),
        (
            "descriptor-globals",
            lambda r: r["retained"][1]["wrapper"].__setitem__("globals_id", -1),
        ),
        (
            "descriptor-metadata",
            lambda r: r["retained"][1]["wrapper"].__setitem__(
                "metadata", {"type": "str", "value": "wrong"}
            ),
        ),
        (
            "descriptor-signature",
            lambda r: r["retained"][1].__setitem__(
                "signature", {"type": "dict", "entries": []}
            ),
        ),
        (
            "native-address",
            lambda r: r["loads"][-1]["exports"]["launch"]["native"].__setitem__(
                "address", 0
            ),
        ),
        (
            "unstable-file",
            lambda r: r["loads"][-1]["file"].__setitem__("stable_during_read", False),
        ),
        ("missing-load", lambda r: r["loads"].pop()),
        ("missing-event", lambda r: r["events"].pop()),
        ("duplicate-event", lambda r: r["events"].append(r["events"][0])),
        ("order", lambda r: r["events"][0].__setitem__("index", 1)),
        ("load-link", lambda r: r["loads"][0].__setitem__("event_index", 99)),
        (
            "native-owner",
            lambda r: r["loads"][1]["exports"]["launch"].__setitem__("owner_id", -1),
        ),
        (
            "native-address-file",
            lambda r: r["loads"][1]["exports"]["launch"]["native"].__setitem__(
                "path", "/wrong"
            ),
        ),
        (
            "alias-origin",
            lambda r: r["loads"][5]["exports"]["launch"].__setitem__("origin_load", 5),
        ),
        ("registry", lambda r: r["loads"][0].__setitem__("registry_id", -1)),
        (
            "retained-native",
            lambda r: r["retained"][0]["wrapper"].__setitem__("native_id", -1),
        ),
        (
            "retained-load",
            lambda r: r["retained"][0].__setitem__("load_index", len(r["loads"]) - 1),
        ),
        (
            "retained-direct",
            lambda r: r["retained"][0]["wrapper"].__setitem__("object_id", -1),
        ),
        ("mapping", lambda r: r["mappings"].pop()),
        ("mapping-path", lambda r: r["mappings"][0].__setitem__("path", None)),
        ("deleted", lambda r: r["mappings"][0].__setitem__("deleted", True)),
        ("export-inventory", lambda r: r["loads"][0]["exports"].pop("load_binary")),
    ]
    rows = []
    for name, change in mutations:
        record = copy.deepcopy(original)
        change(record)
        try:
            lifecycle.validate_records(record)
        except (ValueError, IndexError, KeyError) as error:
            rows.append({"name": name, "error": str(error), "record": record})
        else:
            raise AssertionError("Accepted malformed record: " + name)
    return rows


class NativeLifecycleTests(unittest.TestCase):
    def test_real_reload_and_retained_exports(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reports = []
            for name, observed in [
                ("control", False),
                ("observed", True),
                ("observed", True),
            ]:
                output = root / (str(len(reports)) + ".json")
                result = subprocess.run(
                    [
                        sys.executable,
                        __file__,
                        "--child",
                        str(root / name),
                        str(output),
                        str(int(observed)),
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                reports.append(json.loads(output.read_text()))
            self.assertEqual(reports[0]["values"], reports[1]["values"])
            self.assertEqual(
                reports[0]["retained_values"], reports[1]["retained_values"]
            )
            self.assertEqual(reports[1]["values"], reports[2]["values"])
            self.assertEqual([r["built"] for r in reports], [6, 6, 0])
            self.assertEqual(len({r["pid"] for r in reports}), 3)
            for report in reports[1:]:
                self.assertEqual(len(report["lifecycle"]["loads"]), 12)
                self.assertEqual(len(report["lifecycle"]["retained"]), 12)
                self.assertEqual(len(report["mutations"]), 19)
                self.assertEqual(len(report["malformed"]), 24)
                self.assertNotEqual(
                    report["lifecycle"]["loads"][5]["module"]["object_id"],
                    report["lifecycle"]["loads"][5]["exports"]["launch"]["owner_id"],
                )


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--child":
        source = os.environ.get("T049_SOURCE_ROOT")
        report = run_case(
            Path(sys.argv[2]).resolve(),
            bool(int(sys.argv[4])),
            Path(source) if source else None,
            True,
        )
        Path(sys.argv[3]).write_text(json.dumps(report, indent=2) + "\n")
    else:
        unittest.main()
