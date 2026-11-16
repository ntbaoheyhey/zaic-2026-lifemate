"""Bind selected public-library imports to required distribution RECORD hashes.

This records every relevant distribution, including inactive duplicates. It does
not install, remove, repair, or select a different runtime. RECORD proves local
file consistency with the installed metadata, not upstream wheel authenticity.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import importlib
import io
import re
from importlib import metadata
from pathlib import Path


def normalize(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def file_hash(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def distribution_rows(required, distributions):
    """Do not collapse duplicate normalized names or overwrite versions."""
    result, handles = [], []
    for dist in distributions:
        name = dist.metadata.get("Name", "")
        if normalize(name) not in required:
            continue
        raw = dist.read_text("RECORD")
        entries = list(csv.reader(io.StringIO(raw))) if raw else []
        if any(len(row) != 3 for row in entries):
            raise ValueError("Malformed distribution RECORD")
        record_paths = [
            str(Path(dist.locate_file(row[0])).resolve())
            for row in entries
            if row[0].endswith(".dist-info/RECORD")
        ]
        result.append(
            {
                "name": name,
                "normalized": normalize(name),
                "version": dist.version,
                "metadata_origin": str(getattr(dist, "_path", "unavailable")),
                "record_origins": record_paths,
                "record_present": raw is not None,
                "record_sha256": hashlib.sha256(raw.encode()).hexdigest()
                if raw
                else None,
                "record_entries": len(entries),
            }
        )
        handles.append((dist, entries))
    return result, handles


def bind_file(path, distribution, expected_version, inventory, handles):
    origin = Path(path).resolve()
    if not origin.is_file():
        raise ValueError("Required active import origin is unresolved")
    actual = file_hash(origin)
    matches = []
    for i, (dist, entries) in enumerate(handles):
        if (
            inventory[i]["normalized"] != distribution
            or dist.version != expected_version
        ):
            continue
        for relative, encoded, size in entries:
            if Path(dist.locate_file(relative)).resolve() != origin:
                continue
            if not encoded.startswith("sha256=") or not size.isdigit():
                raise ValueError(
                    "Active file lacks required sha256/size RECORD evidence"
                )
            expected = base64.urlsafe_b64decode(
                encoded.split("=", 1)[1] + "=" * (-len(encoded.split("=", 1)[1]) % 4)
            ).hex()
            if expected != actual or int(size) != origin.stat().st_size:
                raise ValueError("Active imported file differs from approved RECORD")
            matches.append(
                {
                    "distribution_index": i,
                    "record_path": relative,
                    "record_hash": encoded,
                    "record_size": int(size),
                }
            )
    if not matches:
        raise ValueError(
            "Active origin not bound to required distribution version/RECORD"
        )
    return {
        "origin": str(origin),
        "sha256": actual,
        "bytes": origin.stat().st_size,
        "matches": matches,
    }


def audit_origins(
    required,
    module_distribution,
    *,
    distributions=None,
    importer=importlib.import_module,
    version=metadata.version,
    libraries=(),
    version_modules=(),
):
    """Return durable evidence even on failure; the caller must refuse arithmetic."""
    required = {normalize(k): v for k, v in required.items()}
    report = {
        "valid": False,
        "scope": "listed modules and mapped torch libraries only",
        "distributions": [],
        "selected_metadata": {},
        "modules": {},
        "libraries": [],
        "limitations": [
            "No upstream wheel authenticity claim",
            "No claim all installed modules are audited",
            "Inactive duplicates are recorded, never repaired",
        ],
    }
    try:
        if set(version_modules) - set(module_distribution) or any(
            "." in name for name in version_modules
        ):
            raise ValueError("Version contracts require explicit top-level imports")
        inventory, handles = distribution_rows(
            required,
            metadata.distributions() if distributions is None else distributions,
        )
        report["distributions"] = inventory
        for name, expected in required.items():
            selected = version(name)
            report["selected_metadata"][name] = selected
            if selected != expected:
                raise ValueError("Selected metadata version differs: " + name)
        for name, distribution in module_distribution.items():
            module = importer(name)
            spec_origin = getattr(getattr(module, "__spec__", None), "origin", None)
            origin = getattr(module, "__file__", None)
            report["modules"][name] = {
                "file": origin,
                "spec_origin": spec_origin,
                "module_version": module.__dict__.get("__version__"),
                "module_version_contract": name in version_modules,
            }
            module_version = report["modules"][name]["module_version"]
            if (
                name in version_modules
                and module_version is not None
                and str(module_version) != required[normalize(distribution)]
            ):
                raise ValueError("Active module version differs: " + name)
            if (
                not origin
                or not spec_origin
                or Path(origin).resolve() != Path(spec_origin).resolve()
            ):
                raise ValueError("Active module/spec origin unresolved: " + name)
            report["modules"][name].update(
                bind_file(
                    origin,
                    normalize(distribution),
                    required[normalize(distribution)],
                    inventory,
                    handles,
                )
            )
        if callable(libraries):
            libraries = libraries()
        for origin, distribution in libraries:
            report["libraries"].append(
                bind_file(
                    origin,
                    normalize(distribution),
                    required[normalize(distribution)],
                    inventory,
                    handles,
                )
            )
        report["valid"] = True
    except Exception as exc:  # noqa: BLE001 - preserve fail-closed provenance receipt
        report["error"] = {"type": type(exc).__name__, "message": str(exc)}
    return report


def mapped_torch_libraries(torch_origin, maps_path):
    """Return actual mapped torch-owned shared objects, preserving their origins."""
    root = Path(torch_origin).resolve().parent
    found = set()
    for line in Path(maps_path).read_text().splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) != 6 or not fields[-1].startswith("/"):
            continue
        path = Path(fields[-1])
        if path.resolve().is_relative_to(root) and ".so" in path.name:
            if not path.is_file():
                raise ValueError("Mapped torch shared object is missing or deleted")
            found.add(str(path.resolve()))
    if not any(Path(p).name == "libtorch_cuda.so" for p in found):
        raise ValueError("Actual mapped libtorch_cuda origin unavailable")
    return [(p, "torch") for p in sorted(found)]
