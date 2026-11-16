"""T035 read-only, bounded public-library provenance; no tensor operations.

RECORD consistency is local metadata evidence, not wheel authenticity. Each
observation retains failures independently. Import side effects are observed,
never repaired, and process boundaries are explicitly recorded.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import importlib
import io
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

MODULES = {
    "torch": "torch",
    "torch._C": "torch",
    "torch.nn.functional": "torch",
    "torch.nn.attention": "torch",
    "numpy": "numpy",
    "numpy._core._multiarray_umath": "numpy",
    "packaging": "packaging",
    "packaging.version": "packaging",
    "markupsafe": "markupsafe",
    "markupsafe._speedups": "markupsafe",
}
ROOT_VERSIONS = ("torch", "numpy", "packaging", "markupsafe")
LIMITS = {"source": 1048576, "metadata": 16384, "record": 8388608, "image": 4096}
IMAGE_FILES = ("/etc/git_commit", "/etc/build_date")


def normalize(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def error(exc):
    return {"type": type(exc).__name__, "message": str(exc)}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def atomic(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix="." + path.name, dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def fingerprint(path):
    result = {"path": str(path)}
    try:
        path = Path(path).resolve(strict=True)
        result["resolved_path"] = str(path)
        before = path.stat()
        digest, length = hashlib.sha256(), 0
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
                length += len(block)
        after = path.stat()
        result.update(sha256=digest.hexdigest(), bytes=length)
        result["stable_during_read"] = (
            before.st_dev,
            before.st_ino,
            before.st_size,
            before.st_mtime_ns,
        ) == (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
        ) and length == after.st_size
        result["status"] = "ok" if result["stable_during_read"] else "changed"
    except Exception as exc:  # noqa: BLE001 - preserve independent evidence
        result.update(
            status="missing" if isinstance(exc, FileNotFoundError) else "unreadable",
            error=error(exc),
        )
    return result


def bounded_text(path, limit):
    """No truncation: refuse oversized, non-UTF8, or symlink public text."""
    path = Path(path)
    result = {"path": str(path), "limit": limit}
    try:
        if path.is_symlink():
            raise ValueError("Public text symlink refused")
        size = path.stat().st_size
        result["bytes"] = size
        if size > limit:
            return dict(result, status="oversize")
        with path.open("rb") as stream:
            raw = stream.read(limit + 1)
        if len(raw) > limit:
            return dict(result, status="oversize")
        result.update(
            status="ok",
            bytes=len(raw),
            sha256=hashlib.sha256(raw).hexdigest(),
            text=raw.decode("utf-8"),
        )
    except Exception as exc:  # noqa: BLE001
        result.update(
            status="missing" if isinstance(exc, FileNotFoundError) else "unreadable",
            error=error(exc),
        )
    return result


def public_root(dist):
    """Only installed distribution's literal torch/__init__.py, no escapes."""
    origin = Path(dist._path)
    if not origin.name.endswith(".dist-info") or origin.is_symlink():
        raise ValueError("Unsupported or symlink metadata origin")
    base = Path(dist.locate_file("")).absolute()
    if origin.parent.resolve() != base.resolve():
        raise ValueError("Metadata root differs from distribution root")
    path = Path(dist.locate_file("torch/__init__.py")).absolute()
    expected = base / "torch" / "__init__.py"
    if path != expected or path.parent.is_symlink() or path.is_symlink():
        raise ValueError("Public source path confinement failed")
    if path.resolve() != base.resolve() / "torch" / "__init__.py":
        raise ValueError("Public source path escapes distribution")
    return path


def metadata_path(dist, name):
    origin = Path(dist._path)
    base = Path(dist.locate_file(""))
    if (
        not origin.name.endswith(".dist-info")
        or origin.is_symlink()
        or origin.parent.resolve() != base.resolve()
    ):
        raise ValueError("Metadata path confinement failed")
    return origin / name


def inventory(required, distributions):
    rows, handles = [], []
    for dist in distributions:
        try:
            name = dist.metadata.get("Name", "")
            if normalize(name) not in required:
                continue
            row = {
                "name": name,
                "normalized": normalize(name),
                "version": dist.version,
                "metadata_origin": str(getattr(dist, "_path", "unavailable")),
                "version_status": "match"
                if dist.version == required[normalize(name)]
                else "mismatch",
                "record_errors": [],
            }
            rows.append(row)
            entries = []
            handles.append((dist, entries))
            record = metadata_path(dist, "RECORD")
            captured = bounded_text(record, LIMITS["record"])
            row["record"] = {k: v for k, v in captured.items() if k != "text"}
            if row["normalized"] == "torch":
                row["public_metadata"] = {
                    key: bounded_text(metadata_path(dist, key), LIMITS["metadata"])
                    for key in ("WHEEL", "INSTALLER")
                }
            if captured["status"] != "ok":
                continue
            for number, rawline in enumerate(
                captured["text"].splitlines(keepends=True), 1
            ):
                entry = {"line": number, "raw_record_line": rawline}
                try:
                    values = list(csv.reader(io.StringIO(rawline), strict=True))
                    if len(values) != 1 or len(values[0]) != 3:
                        raise ValueError("RECORD row must have exactly three fields")
                    relative, encoded, size = values[0]
                    entry.update(
                        relative_path=relative, encoded_hash=encoded, raw_size=size
                    )
                    entry["resolved_path"] = str(
                        Path(dist.locate_file(relative)).resolve()
                    )
                except Exception as exc:  # noqa: BLE001
                    entry["error"] = error(exc)
                    row["record_errors"].append(entry)
                entries.append(entry)
            row["record_entries"] = len(entries)
        except Exception as exc:  # noqa: BLE001
            rows.append({"inventory_error": error(exc)})
            handles.append((None, []))
    return rows, handles


def decode_record(entry):
    result = dict(entry)
    try:
        encoded = entry["encoded_hash"]
        algorithm, digest = encoded.split("=", 1)
        if algorithm != "sha256" or not re.fullmatch(r"[A-Za-z0-9_-]{43}", digest):
            raise ValueError("Expected unpadded URL-safe sha256 digest")
        decoded = base64.b64decode(digest + "=", altchars=b"-_", validate=True)
        if len(decoded) != 32:
            raise ValueError("Expected 32-byte SHA256")
        if base64.urlsafe_b64encode(decoded).decode().rstrip("=") != digest:
            raise ValueError("Non-canonical SHA256 encoding")
        result["decoded_sha256"] = decoded.hex()
        result["hash_format_status"] = "ok"
    except Exception as exc:  # noqa: BLE001
        result.update(hash_format_status="malformed", hash_error=error(exc))
    if re.fullmatch(r"[0-9]+", entry.get("raw_size", "")):
        result.update(expected_bytes=int(entry["raw_size"]), size_format_status="ok")
    else:
        result["size_format_status"] = "malformed"
    return result


def bind_file(path, distribution, expected_version, rows, handles):
    actual = fingerprint(path)
    result = {
        "actual": actual,
        "distribution": distribution,
        "expected_version": expected_version,
        "candidates": [],
    }
    for index, (_, entries) in enumerate(handles):
        row = rows[index]
        if row.get("normalized") != distribution:
            continue
        for entry in entries:
            if entry.get("resolved_path") != actual.get(
                "resolved_path", str(Path(path).resolve())
            ):
                continue
            candidate = decode_record(entry)
            candidate.update(
                distribution_index=index,
                distribution_name=row["name"],
                version=row["version"],
                metadata_origin=row["metadata_origin"],
                record_sha256=row["record"].get("sha256"),
                path_status="match",
                version_status="match"
                if row["version"] == expected_version
                else "mismatch",
            )
            candidate["hash_status"] = (
                (
                    "match"
                    if candidate["decoded_sha256"] == actual["sha256"]
                    else "mismatch"
                )
                if "decoded_sha256" in candidate and "sha256" in actual
                else "unresolved"
            )
            candidate["size_status"] = (
                (
                    "match"
                    if candidate["expected_bytes"] == actual["bytes"]
                    else "mismatch"
                )
                if "expected_bytes" in candidate and "bytes" in actual
                else "unresolved"
            )
            result["candidates"].append(candidate)
    relevant = [r for r in rows if r.get("normalized") == distribution]
    result["metadata_status"] = "present" if relevant else "missing"
    result["record_statuses"] = [
        r.get("record", {}).get("status", "unavailable") for r in relevant
    ]
    result["path_status"] = "match" if result["candidates"] else "missing_binding"
    result["record_format_status"] = (
        "malformed" if any(r["record_errors"] for r in relevant) else "ok"
    )
    result["after_collection"] = fingerprint(path)
    result["stable"] = same_file(actual, result["after_collection"])
    result["integrity"] = (
        bool(result["candidates"])
        and all(s == "ok" for s in result["record_statuses"])
        and result["stable"]
        and result["record_format_status"] == "ok"
        and all(
            c[k] == "match"
            for c in result["candidates"]
            for k in ("path_status", "version_status", "hash_status", "size_status")
        )
    )
    return result


def same_file(first, second):
    return first.get("status") == second.get("status") == "ok" and all(
        first.get(k) == second.get(k) for k in ("resolved_path", "sha256", "bytes")
    )


def module_state():
    return {name: name in sys.modules for name in MODULES}


def capture_root(dist, output, rows, handles, required):
    result = {"metadata_origin": str(getattr(dist, "_path", "unavailable"))}
    try:
        path = public_root(dist)
        result["binding"] = bind_file(path, "torch", required["torch"], rows, handles)
        captured = bounded_text(path, LIMITS["source"])
        result["source"] = {k: v for k, v in captured.items() if k != "text"}
        if captured["status"] == "ok":
            relative = "public-sources/" + captured["sha256"] + ".json"
            target = output / relative
            payload = {k: captured[k] for k in ("sha256", "bytes", "text")}
            if target.exists():
                if json.loads(target.read_text()) != payload:
                    raise ValueError("Existing public source hash collision")
            else:
                atomic(target, payload)
            result["source"]["capture"] = relative
            result["source"]["matches_binding"] = all(
                captured.get(k) == result["binding"]["actual"].get(k)
                for k in ("sha256", "bytes")
            )
    except Exception as exc:  # noqa: BLE001
        result["error"] = error(exc)
    return result


def mapped_libraries(torch_origins, maps_path=Path("/proc/self/maps")):
    result = {"paths": [], "complete": False}
    try:
        roots = {Path(p).resolve().parent for p in torch_origins}
        found = set()
        for line in maps_path.read_text().splitlines():
            fields = line.split(maxsplit=5)
            if len(fields) != 6 or not fields[-1].startswith("/"):
                continue
            raw = fields[-1]
            clean = raw.removesuffix(" (deleted)")
            path = Path(clean)
            if (
                any(path.resolve().is_relative_to(root) for root in roots)
                and ".so" in path.name
            ):
                found.add((str(path), raw.endswith(" (deleted)")))
        result["paths"] = [
            {"path": p, "deleted_mapping": deleted} for p, deleted in sorted(found)
        ]
        result["cuda_library_present"] = any(
            Path(p).name == "libtorch_cuda.so" for p, _ in found
        )
        result["complete"] = bool(roots) and result["cuda_library_present"]
    except Exception as exc:  # noqa: BLE001
        result["error"] = error(exc)
    return result


def observe(
    stage,
    required,
    output,
    *,
    import_modules=False,
    distributions=None,
    selector=metadata.distribution,
    importer=importlib.import_module,
    library_reader=mapped_libraries,
    image_reader=bounded_text,
):
    """Fixed observations, durable after each independent import and binding."""
    output = Path(output)
    target = output / (stage + ".json")
    if target.exists():
        raise ValueError("Never overwrite an existing boundary")
    report = {
        "stage": stage,
        "started": now(),
        "pid": os.getpid(),
        "executable": sys.executable,
        "python": sys.version,
        "initial_modules": module_state(),
        "complete": False,
        "distributions": [],
        "selected_metadata": {},
        "roots": [],
        "modules": {},
        "libraries": [],
        "readiness_granted": False,
        "authenticity_claim": False,
        "scope": "Ten predetermined modules, distribution torch roots, mapped torch libraries only",
    }
    atomic(target, report)
    try:
        required = {normalize(k): v for k, v in required.items()}
        report["image"] = {
            p: image_reader(Path(p), LIMITS["image"]) for p in IMAGE_FILES
        }
        imported = {}
        report["modules_before_import_sequence"] = module_state()
        if import_modules:
            for name in MODULES:
                entry = {
                    "modules_before_import": module_state(),
                    "version_contract": name in ROOT_VERSIONS,
                }
                report["modules"][name] = entry
                try:
                    imported[name] = importer(name)
                except Exception as exc:  # noqa: BLE001
                    entry["error"] = error(exc)
                entry["modules_after_import"] = module_state()
                atomic(target, report)
        rows, handles = inventory(
            required,
            metadata.distributions() if distributions is None else distributions,
        )
        report["distributions"] = rows
        for name, expected in required.items():
            selected = {"expected_version": expected}
            try:
                dist = selector(name)
                selected.update(
                    name=dist.metadata.get("Name"),
                    version=dist.version,
                    metadata_origin=str(getattr(dist, "_path", "unavailable")),
                    version_status="match" if dist.version == expected else "mismatch",
                )
            except Exception as exc:  # noqa: BLE001
                selected["error"] = error(exc)
            report["selected_metadata"][name] = selected
        for row, (dist, _) in zip(rows, handles, strict=True):
            if row.get("normalized") == "torch":
                report["roots"].append(
                    capture_root(dist, output, rows, handles, required)
                )
                atomic(target, report)
        if import_modules:
            for name, distribution in MODULES.items():
                entry = report["modules"][name]
                if name not in imported:
                    continue
                try:
                    module = imported[name]
                    origin = getattr(module, "__file__", None)
                    spec = getattr(getattr(module, "__spec__", None), "origin", None)
                    version = module.__dict__.get("__version__")
                    entry.update(
                        file=origin,
                        spec_origin=spec,
                        module_version=str(version) if version is not None else None,
                    )
                    entry["version_status"] = "diagnostic_only"
                    if name in ROOT_VERSIONS:
                        entry["version_status"] = (
                            "not_declared"
                            if version is None
                            else "match"
                            if str(version) == required[distribution]
                            else "mismatch"
                        )
                    entry["origin_status"] = (
                        "match"
                        if origin
                        and spec
                        and Path(origin).resolve() == Path(spec).resolve()
                        else "unresolved"
                    )
                    if origin:
                        entry["binding"] = bind_file(
                            origin, distribution, required[distribution], rows, handles
                        )
                    else:
                        entry["missing_file_origin"] = True
                except Exception as exc:  # noqa: BLE001
                    entry["error"] = error(exc)
                atomic(target, report)
            origins = [
                r["binding"]["actual"]["path"]
                for r in report["roots"]
                if "binding" in r
            ]
            active_root = report["modules"].get("torch", {}).get("file")
            if active_root:
                origins.append(active_root)
            try:
                report["mapped_libraries"] = library_reader(origins)
                for item in report["mapped_libraries"]["paths"]:
                    binding = bind_file(
                        item["path"], "torch", required["torch"], rows, handles
                    )
                    report["libraries"].append(dict(item, binding=binding))
                    atomic(target, report)
            except Exception as exc:  # noqa: BLE001
                report["mapped_library_error"] = error(exc)
        report["complete"] = True
    except Exception as exc:  # noqa: BLE001
        report["error"] = error(exc)
    finally:
        bindings = [
            r["binding"]
            for key in ("roots", "libraries")
            for r in report[key]
            if "binding" in r
        ]
        bindings += [r["binding"] for r in report["modules"].values() if "binding" in r]
        for binding in bindings:
            binding["final"] = fingerprint(binding["actual"]["path"])
            binding["stable_through_boundary"] = same_file(
                binding["actual"], binding["final"]
            )
            binding["integrity_at_final"] = (
                binding["integrity"] and binding["stable_through_boundary"]
            )
        for row in report["distributions"]:
            if "record" in row:
                row["record_final"] = fingerprint(row["record"]["path"])
                row["record_stable"] = (
                    row["record"]["status"] == "ok"
                    and all(
                        row["record"].get(k) == row["record_final"].get(k)
                        for k in ("sha256", "bytes")
                    )
                    and row["record_final"].get("status") == "ok"
                )
        report["final_modules"] = module_state()
        report["pre_import_claim"] = (
            not import_modules
            and not any(report["initial_modules"].values())
            and not any(report["final_modules"].values())
        )
        report["finished"] = now()
        atomic(target, report)
        with (output / "journal.jsonl").open("a") as stream:
            stream.write(
                json.dumps(
                    {
                        "stage": stage,
                        "pid": report["pid"],
                        "complete": report["complete"],
                        "report_sha256": fingerprint(target).get("sha256"),
                        "time": now(),
                    }
                )
                + "\n"
            )
            stream.flush()
            os.fsync(stream.fileno())
    return report


def verify_payload(root, expected):
    root = Path(root)
    if fingerprint(root / "manifest.json").get("sha256") != expected:
        raise ValueError("Exact provenance manifest approval required")
    manifest = json.loads((root / "manifest.json").read_text())
    actual = {
        str(p.relative_to(root))
        for p in root.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p != root / "manifest.json"
    }
    if actual != set(manifest["files_sha256"]):
        raise ValueError("Provenance payload inventory differs")
    for name, sha in manifest["files_sha256"].items():
        path = root / name
        if (
            Path(name).is_absolute()
            or ".." in Path(name).parts
            or path.is_symlink()
            or not path.resolve().is_relative_to(root.resolve())
            or fingerprint(path).get("sha256") != sha
        ):
            raise ValueError("Provenance source pin differs")
    config = json.loads((root / "config.json").read_text())
    if config["modules"] != list(MODULES.items()) and config["modules"] != [
        list(x) for x in MODULES.items()
    ]:
        raise ValueError("Fixed module order differs")
    if config["limits"] != LIMITS or config["image_files"] != list(IMAGE_FILES):
        raise ValueError("Fixed public capture scope differs")
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--approved-manifest-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--boundary", choices=("before-install", "after-install"), required=True
    )
    args = parser.parse_args()
    config = verify_payload(args.bundle, args.approved_manifest_sha)
    if Path(__file__).resolve().parent != args.bundle.resolve():
        raise ValueError("Execute only frozen provenance entry point")
    args.output.mkdir(parents=True, exist_ok=args.boundary == "after-install")
    if args.boundary == "before-install":
        report = observe("before-install", config["packages"], args.output)
    else:
        observe("post-install-pre-import", config["packages"], args.output)
        report = observe(
            "post-import", config["packages"], args.output, import_modules=True
        )
    if not report["complete"]:
        raise RuntimeError(
            "Incomplete provenance observation; retained durable evidence"
        )


if __name__ == "__main__":
    main()
