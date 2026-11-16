"""T039 CPU contracts for a closed, target-specific official wheel environment.

These functions inspect metadata and files. They never install packages, import
Torch, change the caller's environment or authorize a numerical experiment.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import re
import zipfile
from email.parser import BytesParser
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlparse

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.tags import compatible_tags, cpython_tags
from packaging.utils import canonicalize_name, parse_wheel_filename

TARGET = {
    "implementation_name": "cpython",
    "implementation_version": "3.13.0",
    "os_name": "posix",
    "platform_machine": "x86_64",
    "platform_python_implementation": "CPython",
    "platform_release": "",
    "platform_system": "Linux",
    "platform_version": "",
    "python_full_version": "3.13.0",
    "python_version": "3.13",
    "sys_platform": "linux",
    "extra": "",
}
PLATFORMS = [f"manylinux_2_{i}_x86_64" for i in range(28, 4, -1)] + [
    "manylinux2014_x86_64",
    "manylinux2010_x86_64",
    "manylinux1_x86_64",
    "linux_x86_64",
]
TORCH_SHA = "554461b76f21211927c776056bcb0b00fb42972364794b686d768ebb0b586366"
TORCH_METADATA_SHA = "3f58d2a0bbf02637643e6bb9b9d5926a0e577b38b37bf82ca930145529e3aafe"
HASH = re.compile(r"[a-f0-9]{64}")
METADATA_LIMIT = 1024 * 1024
RECORD_LIMIT = 8 * 1024 * 1024
STARTUP_LIMIT = 65536


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def active_requirement(raw, extras):
    requirement = Requirement(raw)
    if requirement.url is not None:
        raise ValueError("Unreviewed direct dependency URL")
    active = not requirement.marker or any(
        requirement.marker.evaluate({**TARGET, "extra": extra})
        for extra in [""] + sorted(extras)
    )
    return requirement, active


def dependency_graph(packages, roots):
    """Recompute reachability and extras; never trust stored activation flags."""
    reached = set(roots)
    extras = {name: set() for name in reached}
    while True:
        before = (set(reached), {n: set(v) for n, v in extras.items()})
        for name in sorted(reached):
            if name not in packages:
                raise ValueError("Missing dependency: " + name)
            for raw in packages[name]["requires_dist"]:
                requirement, active = active_requirement(raw, extras[name])
                if not active:
                    continue
                child = canonicalize_name(requirement.name)
                if child not in packages or not requirement.specifier.contains(
                    packages[child]["version"]
                ):
                    raise ValueError("Unsatisfied dependency: " + name + ": " + raw)
                reached.add(child)
                extras.setdefault(child, set()).update(requirement.extras)
        if before == (reached, extras):
            break
    return reached, extras


def validate_closure(closure, direct_text):
    """Require an exact, reachable Linux CPython3.13 closure and upstream pins."""
    if (
        closure.get("target") != TARGET
        or closure.get("platforms") != PLATFORMS
        or closure.get("complete") is not True
        or closure.get("errors") != []
        or closure.get("metadata_only") is not True
        or closure.get("wheels_downloaded") != 0
        or closure.get("direct_sha256") != sha256(direct_text.encode())
        or closure.get("direct_requirements") != direct_text.splitlines()
    ):
        raise ValueError("Unreviewed or incomplete target closure")
    packages = closure["packages"]
    tags = set(cpython_tags((3, 13), abis=["cp313"], platforms=PLATFORMS))
    tags.update(compatible_tags((3, 13), interpreter="cp313", platforms=PLATFORMS))
    roots = {"torch"}
    for line in direct_text.splitlines():
        req = Requirement(line)
        name = canonicalize_name(req.name)
        if (
            req.marker
            or req.extras
            or req.url
            or len(list(req.specifier)) != 1
            or next(iter(req.specifier)).operator != "=="
            or name not in packages
            or packages[name]["version"] != next(iter(req.specifier)).version
        ):
            raise ValueError("Original direct pin changed: " + line)
        roots.add(name)
    for name, row in packages.items():
        wheel_name, version, _, wheel_tags = parse_wheel_filename(row["filename"])
        url = urlparse(row["url"])
        allowed_host = (
            "download-r2.pytorch.org" if name == "torch" else "files.pythonhosted.org"
        )
        if (
            canonicalize_name(name) != name
            or wheel_name != name
            or str(version) != row["version"]
            or not wheel_tags & tags
            or url.scheme != "https"
            or url.hostname != allowed_host
            or url.username
            or url.password
            or url.query
            or url.fragment
            or unquote(url.path).rsplit("/", 1)[-1] != row["filename"]
            or not HASH.fullmatch(row["sha256"])
            or not HASH.fullmatch(row["metadata_sha256"])
            or type(row["bytes"]) is not int
            or row["bytes"] <= 0
            or type(row["metadata_bytes"]) is not int
            or not 0 < row["metadata_bytes"] <= METADATA_LIMIT
        ):
            raise ValueError("Invalid target wheel: " + name)
        if row["requires_python"] and not SpecifierSet(row["requires_python"]).contains(
            "3.13.0"
        ):
            raise ValueError("Target Python rejected: " + name)
        if name.startswith("nvidia-") and "cu12" in name:
            raise ValueError("Unexpected CUDA12 distribution")
    torch = packages["torch"]
    if (
        torch["version"] != "2.11.0+cu130"
        or torch["sha256"] != TORCH_SHA
        or torch["metadata_sha256"] != TORCH_METADATA_SHA
    ):
        raise ValueError("Official Torch wheel changed")
    reached, extras = dependency_graph(packages, roots)
    if reached != set(packages) or any(
        sorted(extras[name]) != row["extras"] for name, row in packages.items()
    ):
        raise ValueError("Closure reachability or extras differ")
    if closure["total_wheel_bytes"] != sum(row["bytes"] for row in packages.values()):
        raise ValueError("Wheel size inventory differs")
    return {"packages": len(packages), "direct": len(roots - {"torch"})}


def safe_member(name):
    path = PurePosixPath(name)
    if (
        not name
        or path.is_absolute()
        or ".." in path.parts
        or "\\" in name
        or str(path) != name
        or "\x00" in name
    ):
        raise ValueError("Unsafe or ambiguous wheel member")
    return path


def read_bounded(archive, name, limit):
    info = archive.getinfo(name)
    if info.file_size > limit:
        raise ValueError("Wheel member exceeds scope")
    return archive.read(info)


def record_rows(data):
    rows = {}
    for row in csv.reader(io.StringIO(data.decode("utf-8"))):
        if len(row) != 3 or row[0] in rows:
            raise ValueError("Malformed or duplicate upstream RECORD")
        safe_member(row[0])
        if row[1] == row[2] == "" and row[0].endswith(".dist-info/RECORD"):
            rows[row[0]] = {"sha256": None, "bytes": None}
            continue
        if not row[1].startswith("sha256=") or not row[2].isdigit():
            raise ValueError("Missing upstream file hash or size")
        encoded = row[1][7:]
        decoded = base64.b64decode(
            encoded + "=" * (-len(encoded) % 4), altchars=b"-_", validate=True
        )
        if (
            len(decoded) != 32
            or base64.urlsafe_b64encode(decoded).decode().rstrip("=") != encoded
        ):
            raise ValueError("Malformed upstream SHA256")
        rows[row[0]] = {"sha256": decoded.hex(), "bytes": int(row[2])}
    return rows


def wheel_reference(path, specification):
    """Read only a hash-verified wheel; no extraction or source execution."""
    path = Path(path)
    before = path.stat()
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if (
        digest.hexdigest() != specification["sha256"]
        or before.st_size != specification["bytes"]
    ):
        raise ValueError("Wheel hash or byte size differs")
    with zipfile.ZipFile(path) as archive:
        names = [i.filename for i in archive.infolist() if not i.is_dir()]
        if len(names) != len(set(names)):
            raise ValueError("Duplicate wheel members")
        for name in names:
            safe_member(name)
            if (archive.getinfo(name).external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("Wheel contains symlink")
        metadata_names = [
            n
            for n in names
            if n.endswith(".dist-info/METADATA") and len(PurePosixPath(n).parts) == 2
        ]
        if len(metadata_names) != 1:
            raise ValueError("Wheel metadata identity is ambiguous")
        metadata_name = metadata_names[0]
        prefix = metadata_name.rsplit("/", 1)[0]
        data = read_bounded(archive, metadata_name, METADATA_LIMIT)
        headers = BytesParser().parsebytes(data)
        wheel_name, version, _, _ = parse_wheel_filename(specification["filename"])
        if (
            sha256(data) != specification["metadata_sha256"]
            or len(data) != specification["metadata_bytes"]
            or canonicalize_name(headers["Name"]) != wheel_name
            or headers["Version"] != str(version)
            or headers.get_all("Requires-Dist", []) != specification["requires_dist"]
            or headers.get("Requires-Python") != specification["requires_python"]
        ):
            raise ValueError("Wheel METADATA differs from reviewed closure")
        rows = record_rows(read_bounded(archive, prefix + "/RECORD", RECORD_LIMIT))
        if set(rows) != set(names):
            raise ValueError("Upstream wheel RECORD inventory differs")
        startup = {}
        for name in names:
            if name.endswith(".pth") or name.rsplit("/", 1)[-1] in {
                "sitecustomize.py",
                "usercustomize.py",
            }:
                startup[name] = read_bounded(archive, name, STARTUP_LIMIT).decode(
                    "utf-8"
                )
            if (
                name != prefix + "/RECORD"
                and rows[name]["bytes"] != archive.getinfo(name).file_size
            ):
                raise ValueError("Upstream RECORD member size differs")
        for name in {metadata_name, prefix + "/WHEEL"} | set(startup):
            data = archive.read(name)
            if sha256(data) != rows[name]["sha256"]:
                raise ValueError("Upstream metadata/startup RECORD hash differs")
    after = path.stat()
    if any(
        getattr(before, key) != getattr(after, key)
        for key in ("st_dev", "st_ino", "st_size", "st_mtime_ns")
    ):
        raise ValueError("Wheel changed during inspection")
    return {
        "filename": specification["filename"],
        "sha256": digest.hexdigest(),
        "bytes": before.st_size,
        "metadata_name": metadata_name,
        "records": rows,
        "startup": startup,
    }
