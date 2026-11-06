"""T039 isolated dependency evidence, reusing T038 independent observation.

No patched-image acceptance is imported into this contract. Native wheel files
must match both the installed RECORD and the verified upstream wheel RECORD.
"""

from __future__ import annotations

import importlib
import os
import sys
from importlib import metadata
from pathlib import Path

import v13_dynamic_modules as dynamic
import v13_native_inventory as n
import v13_provenance_probe as p
import v13_reviewed_image as r
import v13_triton_modules as triton_modules
from v13_runtime_lock import dependency_graph, safe_member, sha256

LOADER_DIRECTORIES = ("/usr/local/nvidia/lib", "/usr/local/nvidia/lib64")
STARTUP = {
    "setuptools:distutils-precedence.pth": {
        "sha256": "2638ce9e2500e572a5e0de7faed6661eb569d1b696fcba07b0dd223da5f5d224",
        "bytes": 151,
        "text": "import os; var = 'SETUPTOOLS_USE_DISTUTILS'; enabled = os.environ.get(var, 'local') == 'local'; enabled and __import__('_distutils_hack').add_shim(); \n",
    }
}
STARTUP_IMPLEMENTATION = {
    "sha256": "df81e6bcba34ee3e3952f776551fb669143b9490fdd6c4caeb32609f97e985b4",
    "bytes": 6755,
}
SETUPTOOLS_WHEEL = "fdd925d5c5d9f62e4b74b30d6dd7828ce236fd6ed998a08d81de62ce5a6310d6"


def child_environment(parent, *, is_directory=lambda x: Path(x).is_dir()):
    """Only the returned child mapping changes; no inherited loader overrides."""
    child = {
        key: value
        for key, value in parent.items()
        if not key.startswith(("LD_", "PYTHON")) and key != "SETUPTOOLS_USE_DISTUTILS"
    }
    directories = [x for x in LOADER_DIRECTORIES if is_directory(x)]
    if directories:
        child["LD_LIBRARY_PATH"] = ":".join(directories)
    return child


def loader_evidence(environment):
    observed = {
        key: value for key, value in environment.items() if key.startswith("LD_")
    }
    expected = child_environment(environment)
    if (
        observed != {k: v for k, v in expected.items() if k.startswith("LD_")}
        or any(key.startswith("PYTHON") for key in environment)
        or "SETUPTOOLS_USE_DISTUTILS" in environment
    ):
        raise ValueError("Child loader/Python environment differs from fixed policy")
    return observed


def site_member(name):
    """Map wheel purelib/platlib; scripts/headers/data never become Python roots."""
    path = safe_member(name)
    parts = path.parts
    if parts[0].endswith(".data"):
        if len(parts) < 3:
            raise ValueError("Malformed wheel data member")
        if parts[1] not in {"purelib", "platlib"}:
            return None
        return Path(*parts[2:])
    return Path(*parts)


def reference_owners(references, site):
    site = Path(site).resolve()
    owners = {}
    for name, reference in references.items():
        for member, identity in reference["records"].items():
            relative = site_member(member)
            if relative is None or identity["sha256"] is None:
                continue
            path = (site / relative).resolve()
            if not path.is_relative_to(site):
                raise ValueError("Wheel reference escapes isolated site")
            owners.setdefault(str(path), []).append(
                {"distribution": name, "member": member, **identity}
            )
    return owners


def check_startup(references):
    """Exact finite allowance supplied in reviewed payload; no execution."""
    actual = {}
    for name, ref in references.items():
        for member, text in ref["startup"].items():
            actual[name + ":" + member] = {
                "sha256": sha256(text.encode()),
                "bytes": len(text.encode()),
                "text": text,
            }
    if actual != STARTUP:
        raise ValueError("Unreviewed startup hook inventory or contents")
    setuptools = references["setuptools"]
    if (
        setuptools["sha256"] != SETUPTOOLS_WHEEL
        or setuptools["records"].get("_distutils_hack/__init__.py")
        != STARTUP_IMPLEMENTATION
    ):
        raise ValueError("Setuptools hook implementation/wheel differs")
    return actual


def startup_state(site):
    module = sys.modules.get("_distutils_hack")
    if module is None:
        raise ValueError("Reviewed startup hook was not active")
    expected = Path(site).resolve() / "_distutils_hack" / "__init__.py"
    actual = p.fingerprint(expected)
    pth = p.fingerprint(Path(site).resolve() / "distutils-precedence.pth")
    finder = getattr(module, "DISTUTILS_FINDER", None)
    if (
        Path(module.__file__).resolve() != expected
        or any(actual.get(k) != v for k, v in STARTUP_IMPLEMENTATION.items())
        or any(
            pth.get(k) != STARTUP["setuptools:distutils-precedence.pth"][k]
            for k in ("sha256", "bytes")
        )
        or type(finder) is not module.DistutilsMetaFinder
        or sum(item is finder for item in sys.meta_path) != 1
        or sum(type(item) is module.DistutilsMetaFinder for item in sys.meta_path) != 1
        or "SETUPTOOLS_USE_DISTUTILS" in os.environ
    ):
        raise ValueError("Reviewed startup source/finder state differs")
    return {
        "source": actual,
        "pth": pth,
        "finder_class": "_distutils_hack.DistutilsMetaFinder",
        "active_instances": 1,
        "SETUPTOOLS_USE_DISTUTILS": None,
    }


def bound_origin(path, required, rows, handles, owners, site):
    path = Path(path).resolve()
    if not path.is_relative_to(Path(site).resolve()):
        raise ValueError("Wheel origin outside isolated site")
    candidates = owners.get(str(path), [])
    if not candidates:
        raise ValueError("No upstream wheel ownership")
    result = {"path": str(path), "owners": [], "valid": False}
    errors = []
    for candidate in candidates:
        name = candidate["distribution"]
        evidence = {"distribution": name, "upstream": candidate}
        result["owners"].append(evidence)
        try:
            binding = p.bind_file(path, name, required[name], rows, handles)
            evidence["installed"] = binding
            if not binding["integrity"] or any(
                binding["actual"].get(key) != candidate[key]
                for key in ("sha256", "bytes")
            ):
                raise ValueError("Upstream/installed/actual identity differs")
            evidence["valid"] = True
        except Exception as exc:  # noqa: BLE001 - preserve every owner
            evidence["error"] = p.error(exc)
            errors.append(evidence["error"])
    # Also reject an installed owner not represented by the authentic wheel set.
    installed_names = {
        rows[i].get("normalized")
        for i, (_, entries) in enumerate(handles)
        if any(e.get("resolved_path") == str(path) for e in entries)
    }
    if installed_names != {c["distribution"] for c in candidates}:
        errors.append(
            {"type": "ValueError", "message": "Unexpected installed ownership"}
        )
    result["errors"] = errors
    result["valid"] = not errors
    return result


def process_evidence(venv, bundle, site):
    venv, bundle, site = (Path(x).resolve() for x in (venv, bundle, site))
    result = {
        "executable": sys.executable,
        "prefix": sys.prefix,
        "base_prefix": sys.base_prefix,
        "exec_prefix": sys.exec_prefix,
        "base_exec_prefix": sys.base_exec_prefix,
        "isolated": sys.flags.isolated,
        "ignore_environment": sys.flags.ignore_environment,
        "no_user_site": sys.flags.no_user_site,
        "sys_path": list(sys.path),
        "loader": loader_evidence(os.environ),
    }
    if (
        Path(sys.prefix).resolve() != venv
        or Path(sys.exec_prefix).resolve() != venv
        or Path(sys.base_prefix).resolve() == venv
        or not Path(os.path.abspath(sys.executable)).is_relative_to(venv)
        or not all(
            result[k] == 1 for k in ("isolated", "ignore_environment", "no_user_site")
        )
        or sys.path.count(str(bundle)) != 1
        or sys.path.count(str(site)) != 1
        or not site.is_relative_to(venv)
    ):
        raise ValueError("Interpreter isolation contract differs")
    config = (venv / "pyvenv.cfg").read_text()
    if "include-system-site-packages = false" not in config.splitlines():
        raise ValueError("System site packages enabled")
    standard = Path(sys.base_prefix).resolve() / "lib"
    for entry in sys.path:
        path = Path(entry).resolve()
        if not entry or (
            path not in {bundle, site}
            and (
                not path.is_relative_to(standard)
                or "site-packages" in path.parts
                or "dist-packages" in path.parts
            )
        ):
            raise ValueError("Unexpected child sys.path entry")
    return result


def mapping_selection(text, site, wheel_basenames=()):
    """Inherited CUDA selector plus every mapped isolated wheel shared object."""
    selected = {x["path"]: x for x in r.selected_mappings(text, [site])}
    for line in text.splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) != 6 or not fields[5].startswith("/"):
            continue
        raw = fields[5]
        path = Path(raw.removesuffix(" (deleted)"))
        if ".so" in path.name and (
            path.resolve().is_relative_to(Path(site).resolve())
            or path.name in wheel_basenames
        ):
            selected[str(path)] = {
                "path": str(path),
                "resolved_path": str(path.resolve()),
                "deleted_mapping": raw.endswith(" (deleted)"),
            }
    return [selected[key] for key in sorted(selected)]


def observe(
    closure,
    references,
    site,
    output,
    *,
    collect_active=True,
    distributions=None,
    modules=None,
    maps_reader=None,
    driver_reader=r.driver_version,
    previous=None,
    require_dynamic=False,
    require_triton=False,
    local_sources=None,
    generated_runtime=None,
    require_generated_utility=False,
    require_generated_launchers=False,
):
    """Complete independent attempts, then strict acceptance; no arithmetic."""
    output, site = Path(output), Path(site).resolve()
    if output.exists():
        raise ValueError("Never overwrite an observation")
    required = {name: row["version"] for name, row in closure["packages"].items()}
    report = {
        "complete_observation": False,
        "accepted": False,
        "metadata": [],
        "modules": [],
        "mappings": [],
        "final_rechecks": [],
        "errors": [],
        "readiness_granted": False,
    }
    tracked = {}
    p.atomic(output, report)
    try:
        if set(references) != set(required) or any(
            references[name].get(key) != closure["packages"][name].get(key)
            for name in required
            for key in ("filename", "sha256", "bytes")
        ):
            raise ValueError("Verified wheel reference inventory differs")
        owners = reference_owners(references, site)
        all_distributions, names, enumeration_errors = [], [], []
        try:
            for dist in (
                metadata.distributions() if distributions is None else distributions
            ):
                all_distributions.append(dist)
                names.append(p.normalize(dist.metadata.get("Name", "")))
        except Exception as exc:  # noqa: BLE001
            enumeration_errors.append(p.error(exc))
        observed_required = {**{name: "unapproved" for name in names}, **required}
        rows, handles, errors, complete = n.inventory(
            observed_required, all_distributions
        )
        complete = complete and not enumeration_errors
        report["distributions"] = rows
        report["overlaps"], report["overlap_errors"] = n.overlaps(rows, handles)
        report["errors"].extend(errors + enumeration_errors)
        if not complete:
            report["errors"].append({"message": "Incomplete distribution enumeration"})
        actual_names = [row.get("normalized") for row in rows]
        if set(actual_names) != set(required) or len(actual_names) != len(
            set(actual_names)
        ):
            report["errors"].append(
                {"message": "Missing/unknown/duplicate distribution"}
            )
        for row, (dist, _) in zip(rows, handles, strict=True):
            item = {"name": row.get("normalized"), "accepted": False}
            report["metadata"].append(item)
            try:
                name = row["normalized"]
                expected = closure["packages"][name]
                if (
                    dist is None
                    or row["version"] != expected["version"]
                    or not Path(row["metadata_origin"]).resolve().is_relative_to(site)
                    or row.get("record_errors")
                    or row.get("record", {}).get("status") != "ok"
                ):
                    raise ValueError("Distribution version/origin/RECORD differs")
                dependency = n.dependency_fields(dist)
                item["dependency_fields"] = dependency
                for captured in (row["record"], dependency):
                    fingerprint = p.fingerprint(captured["path"])
                    tracked[fingerprint.get("resolved_path", captured["path"])] = {
                        **fingerprint,
                        "sha256": captured.get("sha256"),
                        "bytes": captured.get("bytes"),
                        "status": captured.get("status"),
                    }
                    if any(
                        fingerprint.get(key) != captured.get(key)
                        for key in ("sha256", "bytes", "status")
                    ):
                        raise ValueError("Metadata/RECORD changed during observation")
                if (
                    dependency.get("status") != "ok"
                    or not dependency.get("stable")
                    or p.normalize(dependency["name"]) != name
                    or dependency["version"] != expected["version"]
                    or dependency["requires_dist"] != expected["requires_dist"]
                    or dependency["sha256"] != expected["metadata_sha256"]
                    or dependency["bytes"] != expected["metadata_bytes"]
                ):
                    raise ValueError("Target dependency METADATA differs")
                item["binding"] = bound_origin(
                    p.metadata_path(dist, "METADATA"),
                    required,
                    rows,
                    handles,
                    owners,
                    site,
                )
                if not item["binding"]["valid"]:
                    raise ValueError("Metadata wheel binding failed")
                item["accepted"] = True
            except Exception as exc:  # noqa: BLE001
                item["error"] = p.error(exc)
        # All dependency bytes are pinned; independently recompute target graph.
        report["dependencies"] = n.attempt(
            lambda: sorted(dependency_graph(closure["packages"], set(required))[0])
        )
        if collect_active:
            current_modules = dict(sys.modules) if modules is None else dict(modules)
            maps = (
                Path("/proc/self/maps").read_text()
                if maps_reader is None
                else maps_reader()
            )
            generated = {}
            if generated_runtime is not None:

                def bind_generated_source(path):
                    tracked[str(path)] = p.fingerprint(path)
                    return bound_origin(path, required, rows, handles, owners, site)

                generated = generated_runtime.observe(
                    bind_generated_source,
                    maps,
                    require_utility=require_generated_utility,
                    require_launchers=require_generated_launchers,
                )
                report["generated"] = generated
                if not generated["accepted"]:
                    report["errors"].append(
                        {"message": "Generated extension evidence failed"}
                    )
            local_sources = local_sources or {}
            if set(local_sources) - set(current_modules):
                report["errors"].append(
                    {
                        "message": "Required immutable local module missing",
                        "missing": sorted(set(local_sources) - set(current_modules)),
                    }
                )
            if not set(p.MODULES) <= set(current_modules):
                report["errors"].append(
                    {"message": "Fixed public module scope missing"}
                )
            if require_dynamic and not dynamic.NAMES <= set(current_modules):
                report["errors"].append(
                    {
                        "message": "Fixed dynamic module scope missing",
                        "missing": sorted(dynamic.NAMES - set(current_modules)),
                    }
                )
            triton_present = triton_modules.TREE_NAMES & set(current_modules)
            triton_required = require_triton or bool(triton_present)
            triton_missing = triton_modules.TREE_NAMES - set(current_modules)
            report["triton_inventory"] = {
                "mandatory": require_triton,
                "required": triton_required,
                "present": sorted(triton_present),
                "missing": sorted(triton_missing),
                "accepted": not triton_required or not triton_missing,
            }
            if triton_required and triton_missing:
                report["errors"].append(
                    {
                        "message": "Fixed Triton native subtree missing",
                        "missing": sorted(triton_missing),
                    }
                )
            for name, module in sorted(current_modules.items()):
                try:
                    raw = dynamic.describe(module)
                    if name in generated.get("modules", {}):
                        binding = generated["modules"][name]
                        report["modules"].append(
                            {
                                "name": name,
                                "path": raw["file"],
                                "raw": raw,
                                "kind": "generated_extension",
                                "binding": binding,
                                "accepted": bool(
                                    generated["accepted"]
                                    and binding["accepted"]
                                    and binding["object_id"] == id(module)
                                ),
                            }
                        )
                        continue
                    if name in local_sources:
                        expected = local_sources[name]
                        item = {
                            "name": name,
                            "path": raw["file"],
                            "raw": raw,
                            "kind": "immutable_local",
                            "accepted": False,
                        }
                        report["modules"].append(item)
                        try:
                            path = Path(expected["path"]).resolve()
                            actual = p.fingerprint(path)
                            item["source"] = actual
                            tracked[str(path)] = actual
                            specification = getattr(module, "__spec__", None)
                            if (
                                module is not expected["module"]
                                or Path(raw["file"]).resolve() != path
                                or specification is None
                                or Path(specification.origin).resolve() != path
                                or Path(
                                    specification.loader.get_filename(name)
                                ).resolve()
                                != path
                                or actual.get("status") != "ok"
                                or actual.get("sha256") != expected["sha256"]
                            ):
                                raise ValueError(
                                    "Immutable local module binding differs"
                                )
                            item["accepted"] = True
                        except Exception as exc:  # noqa: BLE001
                            item["error"] = p.error(exc)
                        continue
                    if name in dynamic.NAMES or name in triton_modules.NAMES:
                        item = {
                            "name": name,
                            "path": raw["file"],
                            "raw": raw,
                            "accepted": False,
                        }
                        report["modules"].append(item)
                        try:

                            def bind_dynamic_file(path):
                                tracked[str(path)] = p.fingerprint(path)
                                return bound_origin(
                                    path, required, rows, handles, owners, site
                                )

                            binder = (
                                dynamic.bind
                                if name in dynamic.NAMES
                                else triton_modules.bind
                            )
                            binder(
                                name,
                                module,
                                current_modules,
                                site,
                                bind_dynamic_file,
                                item,
                            )
                            item["accepted"] = True
                        except Exception as exc:  # noqa: BLE001
                            item["error"] = p.error(exc)
                        continue
                    fields = dynamic.dictionary(module)
                    origin = fields.get("__file__")
                    if name in p.MODULES and (
                        not origin or not Path(origin).resolve().is_relative_to(site)
                    ):
                        report["modules"].append(
                            {
                                "name": name,
                                "path": origin,
                                "raw": raw,
                                "kind": "ordinary",
                                "accepted": False,
                                "error": {
                                    "message": "Fixed public module missing/outside isolated origin"
                                },
                            }
                        )
                        continue
                    if not origin:
                        namespace = fields.get("__path__", ())
                        if (
                            name.startswith(("torch.", triton_modules.ROOT + "."))
                            and not namespace
                        ):
                            report["modules"].append(
                                {
                                    "name": name,
                                    "path": None,
                                    "raw": raw,
                                    "kind": "unknown_dynamic",
                                    "accepted": False,
                                    "error": {
                                        "message": "Unknown dynamic object without origin"
                                    },
                                }
                            )
                        for entry in namespace:
                            path = Path(entry).resolve()
                            if (
                                "site-packages" in path.parts
                                or "dist-packages" in path.parts
                            ) and not path.is_relative_to(site):
                                report["modules"].append(
                                    {
                                        "name": name,
                                        "path": str(path),
                                        "raw": raw,
                                        "kind": "namespace",
                                        "accepted": False,
                                        "error": {
                                            "message": "Outside-venv namespace path"
                                        },
                                    }
                                )
                        continue
                    path = Path(origin).resolve()
                    # Observe every active wheel file; reject outside-site third-party roots.
                    if not path.is_relative_to(site):
                        standard = Path(sys.base_prefix).resolve() / "lib"
                        payload = Path(__file__).resolve().parent
                        if (
                            "site-packages" in path.parts
                            or "dist-packages" in path.parts
                            or (
                                not path.is_relative_to(standard)
                                and path.parent != payload
                            )
                        ):
                            report["modules"].append(
                                {
                                    "name": name,
                                    "path": str(path),
                                    "raw": raw,
                                    "kind": "ordinary",
                                    "accepted": False,
                                    "error": {
                                        "message": "Outside-venv active wheel module"
                                    },
                                }
                            )
                        continue
                    item = {
                        "name": name,
                        "path": str(path),
                        "raw": raw,
                        "kind": "ordinary",
                        "accepted": False,
                    }
                    report["modules"].append(item)
                    try:
                        dynamic.ordinary_origin(module)
                        item["binding"] = bound_origin(
                            path, required, rows, handles, owners, site
                        )
                        if not item["binding"]["valid"]:
                            raise ValueError("Active module wheel binding failed")
                        if name in p.MODULES and {
                            owner["distribution"] for owner in item["binding"]["owners"]
                        } != {p.MODULES[name]}:
                            raise ValueError("Fixed module distribution differs")
                        tracked[str(path)] = p.fingerprint(path)
                        item["accepted"] = True
                    except Exception as exc:  # noqa: BLE001
                        item["error"] = p.error(exc)
                except Exception as exc:  # noqa: BLE001 - keep later module/native evidence
                    report["modules"].append(
                        {
                            "name": name,
                            "accepted": False,
                            "kind": "unresolved",
                            "error": p.error(exc),
                        }
                    )
            fixed = [item for item in report["modules"] if item["name"] in p.MODULES]
            if len(fixed) != len(p.MODULES) or not all(
                item["accepted"] for item in fixed
            ):
                report["errors"].append(
                    {"message": "Incomplete accepted fixed public module bindings"}
                )
            basenames = {Path(path).name for path in owners if ".so" in Path(path).name}
            selected = mapping_selection(maps, site, basenames)
            generated_paths = {
                row["resolved_path"]
                for row in generated.get("presence", {}).get("mapping_rows", [])
            }
            selected_paths = {row["resolved_path"] for row in selected}
            selected.extend(
                {
                    "path": path,
                    "resolved_path": path,
                    "deleted_mapping": False,
                }
                for path in sorted(generated_paths - selected_paths)
            )
            report["requested_mappings"] = selected
            report["driver"] = n.attempt(driver_reader)
            for selection in selected:
                item = {**selection, "accepted": False}
                report["mappings"].append(item)
                try:
                    path = Path(item["resolved_path"])
                    item["actual"] = p.fingerprint(path)
                    tracked[str(path)] = item["actual"]
                    if item["deleted_mapping"] or item["actual"].get("status") != "ok":
                        raise ValueError("Deleted/missing/unstable mapping")
                    if str(path) in generated_paths:
                        item["classification"] = "generated_extension"
                        if not generated["accepted"]:
                            raise ValueError("Generated mapping census failed")
                    elif path.is_relative_to(site):
                        item["classification"] = "isolated_wheel"
                        item["binding"] = bound_origin(
                            path, required, rows, handles, owners, site
                        )
                        if not item["binding"]["valid"]:
                            raise ValueError("Native wheel binding failed")
                    elif r.DRIVER_NAMES.fullmatch(path.name) and any(
                        path.is_relative_to(Path(root).resolve())
                        for root in r.DRIVER_ROOTS
                    ):
                        item["classification"] = "system_nvidia_driver"
                    else:
                        raise ValueError("Unknown or outside-venv CUDA mapping")
                    item["accepted"] = True
                except Exception as exc:  # noqa: BLE001
                    item["error"] = p.error(exc)
                p.atomic(output, report)
        report["complete_observation"] = complete
    except Exception as exc:  # noqa: BLE001 - durable outer scope failure
        report["errors"].append(p.error(exc))
    finally:
        report["tracked"] = tracked
        for boundary, originals in (
            ("current", tracked),
            ("previous", (previous or {}).get("tracked", {})),
        ):
            for path, original in originals.items():
                current = n.attempt(p.fingerprint, path)
                report["final_rechecks"].append(
                    {
                        "boundary": boundary,
                        "path": path,
                        **current,
                        "same_file": current["observed"]
                        and p.same_file(original, current["value"]),
                    }
                )
        driver = report.get("driver", {}).get("value", {})
        driver_version = n.attempt(
            lambda: int(driver.get("version", "0").split(".")[0])
        )
        report["accepted"] = bool(
            report["complete_observation"]
            and not report["errors"]
            and not report.get("overlap_errors")
            and not any(item["conflicting"] for item in report.get("overlaps", []))
            and report.get("dependencies", {}).get("observed")
            and len(report["metadata"]) == len(required)
            and all(item["accepted"] for item in report["metadata"])
            and all(item["same_file"] for item in report["final_rechecks"])
            and (
                not collect_active
                or (
                    report["mappings"]
                    and all(
                        item["accepted"]
                        for item in report["modules"] + report["mappings"]
                    )
                    and report.get("driver", {}).get("observed")
                    and driver_version.get("observed")
                    and driver_version["value"] >= 580
                    and any(
                        item.get("classification") == "system_nvidia_driver"
                        for item in report["mappings"]
                    )
                )
            )
        )
        p.atomic(output, report)
    return report


def import_fixed_modules():
    """Same ten public modules as T038, no tensor creation or model loading."""
    return {name: importlib.import_module(name) for name in p.MODULES}
