"""T040 read-only inherited startup evidence; no customization is executed."""

from __future__ import annotations

import hashlib
import importlib.machinery
import importlib.util
import os
import stat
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


def raw_field(value):
    if type(value) is str and len(value) > 4096:
        return {"prefix": value[:4096], "length": len(value), "oversize": True}
    return dynamic.scalar(value)


def path_evidence(filename, limit=4096, allow_missing=False):
    """Capture one finite lexical alias and its strict, bounded referent."""
    result = {
        "path": raw_field(filename),
        "startup_path": True,
        "limit": limit,
        "allow_missing": allow_missing,
    }
    try:
        if type(filename) is not str or len(filename) > 4096:
            raise ValueError("Invalid bounded startup filename")
        path = Path(filename)
        if not path.is_absolute():
            raise ValueError("Startup filename must be absolute")
        before_link = path.lstat()
        result["kind"] = (
            "symlink"
            if stat.S_ISLNK(before_link.st_mode)
            else "regular"
            if stat.S_ISREG(before_link.st_mode)
            else "other"
        )
        result["link_target"] = str(path.readlink()) if path.is_symlink() else None
        canonical = path.resolve(strict=True)
        result["resolved_path"] = str(canonical)
        before = canonical.stat()
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("Startup referent must be a regular file")
        if before.st_size > limit:
            raise ValueError("Startup file exceeds bounded read")
        with canonical.open("rb") as stream:
            opened = os.fstat(stream.fileno())
            raw = stream.read(limit + 1)
            closed = os.fstat(stream.fileno())
        if len(raw) > limit:
            raise ValueError("Startup file exceeds bounded read")
        result.update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
        after = canonical.stat()
        after_link = path.lstat()
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_mode")
        result["stable_during_read"] = (
            all(
                getattr(before, k) == getattr(s, k)
                for s in (opened, closed, after)
                for k in fields
            )
            and all(getattr(before_link, k) == getattr(after_link, k) for k in fields)
            and path.resolve(strict=True) == canonical
            and len(raw) == after.st_size
        )
        result["status"] = "ok" if result["stable_during_read"] else "changed"
    except Exception as exc:  # noqa: BLE001 - preserve all sibling candidates
        if (
            isinstance(exc, FileNotFoundError)
            and allow_missing
            and "kind" not in result
        ):
            result.update(status="absent", kind="absent", link_target=None)
        else:
            result.update(status="unreadable", error=p.error(exc))
    return result


def same_path(first, second):
    return first.get("status") in ("ok", "absent") and all(
        first.get(key) == second.get(key)
        for key in (
            "status",
            "path",
            "kind",
            "link_target",
            "resolved_path",
            "sha256",
            "bytes",
        )
    )


def spec_evidence(spec):
    if spec is None:
        return None
    raw = dynamic.dictionary(spec)
    return {
        "name": raw_field(raw.get("name")),
        "origin": raw_field(raw.get("origin")),
        "cached": raw_field(raw.get("_cached")),
        "loader_type": dynamic.type_name(raw.get("loader")),
        "loader_name": raw_field(dynamic.dictionary(raw.get("loader")).get("name")),
        "loader_path": raw_field(dynamic.dictionary(raw.get("loader")).get("path")),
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
    base_prefix = Path(sys.base_prefix if base_prefix is None else base_prefix)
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
        specs = {}
        for name in ("sitecustomize", "wrapt"):

            def capture_spec(name=name):
                specs[name] = resolver(name)
                result[name + "_spec"] = spec_evidence(specs[name])

            attempt(name + "_spec", capture_spec)

        def inspect_source():
            spec = specs.get("sitecustomize")
            checks = {
                "Customization/wrapt present or resolvable": not any(
                    result["memberships"].values()
                )
                and specs.get("wrapt") is None,
                "Earlier pip check unsuccessful": earlier_pip_check.get("returncode")
                == 0,
            }
            if spec is None:
                result["kind"] = "explicit_absence"
                checks["Absent customization has earlier warning"] = (
                    earlier_pip_check.get("stderr") == ""
                )
            else:
                result["kind"] = "reviewed_early_failure"
                fields = dynamic.dictionary(spec)
                loader = fields.get("loader")
                loader_fields = dynamic.dictionary(loader)
                expected = str(base_prefix / "lib" / "python3.13" / "sitecustomize.py")
                paths = result["paths"] = {}

                def track(identity):
                    filename = identity.get("path")
                    if type(filename) is str:
                        result["tracked"].setdefault(filename, identity)

                for role, filename in (
                    ("selected", fields.get("origin")),
                    ("expected", expected),
                    ("loader", loader_fields.get("path")),
                ):
                    identity = paths[role] = path_evidence(filename)
                    track(identity)
                    if identity.get("resolved_path"):
                        referent = path_evidence(identity["resolved_path"])
                        identity["referent"] = referent
                        track(referent)
                    if identity.get("status") != "ok":
                        result["errors"].append(
                            {
                                "boundary": role + "_path",
                                "message": "Startup path observation failed",
                                "detail": identity.get("error"),
                            }
                        )
                result["source"] = paths["selected"]

                def inspect_cache():
                    filename = loader_fields.get("path")
                    if (
                        type(filename) is not str
                        or len(filename) > 4096
                        or not Path(filename).is_absolute()
                    ):
                        raise ValueError("Invalid lexical cache source filename")
                    cache = importlib.util.cache_from_source(filename)
                    identity = path_evidence(cache, limit=1048576, allow_missing=True)
                    result["cache"] = {
                        "path": cache,
                        "exists": identity.get("status") != "absent",
                        "identity": identity,
                        "source_filename": filename,
                        "selection_not_execution_history": True,
                    }
                    track(identity)
                    if identity.get("status") not in ("ok", "absent"):
                        raise ValueError("Customization cache observation failed")

                attempt("cache", inspect_cache)
                checks.update(
                    {
                        "Customization spec differs": fields.get("name")
                        == "sitecustomize",
                        "Customization lexical origin differs": fields.get("origin")
                        == expected,
                        "Customization loader type differs": type(loader)
                        is importlib.machinery.SourceFileLoader,
                        "Customization loader name differs": loader_fields.get("name")
                        == "sitecustomize",
                        "Customization lexical loader filename differs": loader_fields.get(
                            "path"
                        )
                        == expected,
                        "Customization canonical identities differ": all(
                            x.get("status") == "ok"
                            and x.get("resolved_path")
                            == paths["expected"].get("resolved_path")
                            for x in paths.values()
                        ),
                        "Customization source differs": all(
                            paths["selected"].get(k) == v
                            for k, v in expected_source.items()
                        ),
                        "Earlier-process early failure witness differs": earlier_pip_check.get(
                            "stderr"
                        )
                        == WARNING,
                    }
                )
            for message, passed in checks.items():
                if not passed:
                    result["errors"].append({"boundary": "source", "message": message})

        attempt("source", inspect_source)
    result["complete_observation"] = (
        "sitecustomize_spec" in result and "wrapt_spec" in result
    )
    for boundary, entries in (
        ("current", result["tracked"]),
        ("previous", (previous or {}).get("tracked", {})),
    ):
        for path, original in entries.items():
            actual = (
                path_evidence(path, original["limit"], original["allow_missing"])
                if original.get("startup_path")
                else p.fingerprint(path)
            )
            result["final_rechecks"].append(
                {
                    "boundary": boundary,
                    "path": path,
                    "same_file": same_path(original, actual)
                    if original.get("startup_path")
                    else p.same_file(original, actual),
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
