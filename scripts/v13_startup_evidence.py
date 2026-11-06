"""T040 read-only inherited startup evidence; no customization is executed."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
from pathlib import Path

import v13_dynamic_modules as dynamic
import v13_provenance_probe as p

SOURCE_SHA = "17dae20c1ae86840ecf56e9dbffd691ed3501d49e693e2846b2bb298fac32b7b"
SOURCE_BYTES = 3799
SETUPTOOLS_SOURCE = {
    "sha256": "df81e6bcba34ee3e3952f776551fb669143b9490fdd6c4caeb32609f97e985b4",
    "bytes": 6755,
}
WARNING = (
    "Error in sitecustomize; set PYTHONVERBOSE for traceback:\n"
    "ModuleNotFoundError: No module named 'wrapt'\n"
)


def spec_evidence(spec):
    if spec is None:
        return None
    raw = dynamic.dictionary(spec)
    return {
        "name": dynamic.scalar(raw.get("name")),
        "origin": dynamic.scalar(raw.get("origin")),
        "cached": dynamic.scalar(raw.get("_cached")),
        "loader_type": dynamic.type_name(raw.get("loader")),
        "has_location": raw.get("_set_fileattr"),
    }


def observe(
    earlier_pip_check,
    *,
    modules=None,
    hooks=None,
    resolver=None,
    base_prefix=None,
    previous=None,
    expected_source=None,
):
    """A labelled earlier-process witness plus actual child source and state."""
    modules = dict(sys.modules) if modules is None else dict(modules)
    hooks = list(sys.meta_path) if hooks is None else list(hooks)
    resolver = importlib.util.find_spec if resolver is None else resolver
    base_prefix = Path(
        sys.base_prefix if base_prefix is None else base_prefix
    ).resolve()
    expected_source = expected_source or {"sha256": SOURCE_SHA, "bytes": SOURCE_BYTES}
    result = {
        "accepted": False,
        "complete_observation": False,
        "earlier_process_witness": {
            "process": "pip-check",
            "stderr": earlier_pip_check.get("stderr"),
            "returncode": earlier_pip_check.get("returncode"),
            "not_actual_child_stderr": True,
        },
        "memberships": {
            name: name in modules
            for name in ("sitecustomize", "wrapt", "usercustomize")
        },
        "hooks": [],
        "errors": [],
        "tracked": {},
        "final_rechecks": [],
    }

    def attempt(label, operation):
        try:
            return operation()
        except Exception as exc:  # noqa: BLE001 - all boundaries remain visible
            result["errors"].append({"boundary": label, **p.error(exc)})
            return None

    def inspect_hooks():
        expected = [
            importlib.machinery.BuiltinImporter,
            importlib.machinery.FrozenImporter,
            importlib.machinery.PathFinder,
        ]
        distutils = modules.get("_distutils_hack")
        finder = dynamic.dictionary(distutils).get("DISTUTILS_FINDER")
        finder_class = dynamic.dictionary(distutils).get("DistutilsMetaFinder")
        seen = []
        for hook in hooks:
            item = {"type": dynamic.type_name(hook), "accepted": False}
            result["hooks"].append(item)
            try:
                if any(hook is candidate for candidate in expected):
                    item.update(
                        kind="frozen_stdlib",
                        module=hook.__module__,
                        qualname=hook.__qualname__,
                    )
                    implementation = vars(hook).get("find_spec")
                    code = getattr(
                        getattr(implementation, "__func__", None), "__code__", None
                    )
                    item["implementation_filename"] = code.co_filename if code else None
                    if (
                        hook.__module__
                        not in ("_frozen_importlib", "_frozen_importlib_external")
                        or not code
                        or code.co_filename
                        != "<frozen "
                        + hook.__module__.replace(
                            "_frozen_importlib_external",
                            "importlib._bootstrap_external",
                        ).replace("_frozen_importlib", "importlib._bootstrap")
                        + ">"
                    ):
                        raise ValueError("Builtin importer implementation differs")
                    seen.append(expected.index(hook))
                    item["accepted"] = True
                elif (
                    finder is not None and hook is finder and type(hook) is finder_class
                ):
                    item.update(
                        kind="reviewed_setuptools",
                        module=type(hook).__module__,
                        qualname=type(hook).__qualname__,
                    )
                    if (
                        item["module"] != "_distutils_hack"
                        or item["qualname"] != "DistutilsMetaFinder"
                    ):
                        raise ValueError("Setuptools finder identity differs")
                    # The exact file bytes/finder relationship are additionally checked by startup_state.
                    path = dynamic.ordinary_origin(distutils, "_distutils_hack")
                    item["class_source"] = dynamic.class_source(
                        type(hook),
                        "_distutils_hack",
                        "DistutilsMetaFinder",
                        distutils,
                        path,
                    )
                    item["source"] = p.fingerprint(path)
                    result["tracked"][str(path)] = item["source"]
                    if any(
                        item["source"].get(k) != v for k, v in SETUPTOOLS_SOURCE.items()
                    ):
                        raise ValueError("Setuptools finder source differs")
                    seen.append(3)
                    item["accepted"] = True
                else:
                    item["error"] = {"message": "Unreviewed meta_path hook"}
            except Exception as exc:  # noqa: BLE001 - retain later hooks
                item["error"] = p.error(exc)
        if (
            sorted(seen) != [0, 1, 2, 3]
            or len(hooks) != 4
            or not all(x["accepted"] for x in result["hooks"])
        ):
            raise ValueError("Startup importer inventory differs")

    attempt("hooks", inspect_hooks)
    # Do not call an unknown finder even for a read-only spec request.
    if result["errors"]:
        result["errors"].append(
            {
                "boundary": "spec",
                "message": "Spec resolution refused after importer failure",
            }
        )
    else:

        def inspect_source():
            spec = resolver("sitecustomize")
            result["sitecustomize_spec"] = spec_evidence(spec)
            wrapt = resolver("wrapt")
            result["wrapt_spec"] = spec_evidence(wrapt)
            if any(result["memberships"].values()) or wrapt is not None:
                raise ValueError("Customization/wrapt present or resolvable")
            if earlier_pip_check.get("returncode") != 0:
                raise ValueError("Earlier pip check unsuccessful")
            if spec is None:
                result["kind"] = "explicit_absence"
                if earlier_pip_check.get("stderr") != "":
                    raise ValueError("Absent customization has earlier warning")
                return
            result["kind"] = "reviewed_early_failure"
            fields = dynamic.dictionary(spec)
            origin = fields.get("origin")
            loader = fields.get("loader")
            if fields.get("name") != "sitecustomize" or not isinstance(origin, str):
                raise ValueError("Customization spec differs")
            path = Path(origin).resolve()
            if (
                path != base_prefix / "lib" / "python3.13" / "sitecustomize.py"
                or type(loader) is not importlib.machinery.SourceFileLoader
                or loader.name != "sitecustomize"
                or Path(loader.path).resolve() != path
            ):
                raise ValueError("Customization selected path/loader differs")
            if path.stat().st_size > 4096:
                raise ValueError("Customization source exceeds bounded read")
            identity = p.fingerprint(path)
            result["source"] = identity
            result["tracked"][str(path)] = identity
            if identity.get("status") != "ok" or any(
                identity.get(k) != v for k, v in expected_source.items()
            ):
                raise ValueError("Customization source differs")
            cache = Path(importlib.util.cache_from_source(str(path)))
            result["cache"] = {
                "path": str(cache),
                "exists": cache.exists(),
                "selection_not_execution_history": True,
            }
            if cache.exists():
                if cache.stat().st_size > 1048576:
                    raise ValueError("Customization cache exceeds bounded read")
                result["cache"]["identity"] = p.fingerprint(cache)
                result["tracked"][str(cache)] = result["cache"]["identity"]
            if earlier_pip_check.get("stderr") != WARNING:
                raise ValueError("Earlier-process early failure witness differs")

        attempt("source", inspect_source)
    result["complete_observation"] = (
        "sitecustomize_spec" in result and "wrapt_spec" in result
    )
    for boundary, entries in (
        ("current", result["tracked"]),
        ("previous", (previous or {}).get("tracked", {})),
    ):
        for path, original in entries.items():
            actual = p.fingerprint(path)
            result["final_rechecks"].append(
                {
                    "boundary": boundary,
                    "path": path,
                    "same_file": p.same_file(original, actual),
                    "actual": actual,
                }
            )
    result["accepted"] = bool(
        result["complete_observation"]
        and not result["errors"]
        and all(x["same_file"] for x in result["final_rechecks"])
    )
    return result


def validate_child_stderr(summary, stderr):
    """Final actual-child witness; this can invalidate an otherwise finite result."""
    kind = summary.get("startup_kind")
    expected = (
        ""
        if kind == "explicit_absence"
        else WARNING
        if kind == "reviewed_early_failure"
        else None
    )
    if expected is None or not stderr.startswith(expected):
        raise ValueError(
            "Actual child startup stderr differs from prospective contract"
        )
    remainder = stderr[len(expected) :]
    startup_markers = (
        "Error in sitecustomize",
        "Error in usercustomize",
        "Error processing line",
    )
    if any(marker in remainder for marker in startup_markers):
        raise ValueError("Additional or conflicting child startup error")
    return {
        "process": "component-child",
        "stderr": stderr,
        "startup_kind": kind,
        "accepted": True,
        "startup_prefix": expected,
        "later_stderr_preserved": remainder,
    }
