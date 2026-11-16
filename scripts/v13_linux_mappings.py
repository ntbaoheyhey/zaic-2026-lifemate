"""Source-bound Linux maps parsing and generated native address ownership (T053)."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import v13_cuda_receipts as receipts

LINE = re.compile(
    r"([0-9a-fA-F]+)-([0-9a-fA-F]+) ([r-][w-][x-][ps]) "
    r"([0-9a-fA-F]+) ([0-9a-fA-F]+):([0-9a-fA-F]+) ([0-9]+)(?: +(.*))?"
)


def linux_device(device):
    """Decode Linux/glibc dev_t regardless of the offline reader's host platform."""
    if type(device) is not int or not 0 <= device < 2**64:
        raise ValueError("Linux device is not an unsigned 64-bit integer")
    major = ((device >> 8) & 0xFFF) | ((device >> 32) & 0xFFFFF000)
    minor = (device & 0xFF) | ((device >> 12) & 0xFFFFFF00)
    return major, minor


def parse(raw):
    """Preserve the full pathname and kernel identities, without stat substitution."""
    if type(raw) is not bytes or not raw or not raw.endswith(b"\n") or b"\x00" in raw:
        raise ValueError("Linux maps must be raw bytes without NUL")
    text = raw.decode("utf-8", errors="strict")
    rows = []
    for number, line in enumerate(text.splitlines()):
        match = LINE.fullmatch(line)
        if match is None:
            raise ValueError("Malformed Linux maps record")
        start, end, permissions, offset, major, minor, inode, pathname = match.groups()
        start, end = int(start, 16), int(end, 16)
        if start >= end or end >= 2**64 or (rows and start < rows[-1]["end"]):
            raise ValueError("Duplicate, unordered or overlapping Linux maps ranges")
        pathname = pathname or ""
        if "\\012" in pathname or any(
            int(value, base) >= maximum
            for value, base, maximum in (
                (major, 16, 2**32),
                (minor, 16, 2**32),
                (inode, 10, 2**64),
                (offset, 16, 2**64),
            )
        ):
            raise ValueError("Ambiguous pathname or overflowing Linux mapping identity")
        deleted = pathname.endswith(" (deleted)")
        rows.append(
            {
                "index": number,
                "raw": line,
                "start": start,
                "end": end,
                "permissions": permissions,
                "offset": int(offset, 16),
                "device_major": int(major, 16),
                "device_minor": int(minor, 16),
                "inode": int(inode),
                "pathname": pathname,
                "path": pathname.removesuffix(" (deleted)"),
                "deleted": deleted,
            }
        )
    return {
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "raw_bytes": len(raw),
        "rows": rows,
    }


def bind(raw, cache_root, loads, *, current_files):
    """Join captured files and dladdr to all generated ranges and actual permissions.

    ``current_files`` is a separate stable-file observation. Kernel device and inode
    always come from ``raw``. Synthetic callers must label the report externally.
    """
    report = parse(raw)
    root = Path(cache_root)
    files = {}
    for load in loads:
        file = load["file"]
        path = file["resolved_path"]
        if path in files and not receipts.same_file(file, files[path]):
            raise ValueError("Conflicting captured identities for one native image")
        if (
            file["path"] != path
            or not file.get("stable_during_read")
            or file.get("status") != "ok"
            or path not in current_files
            or not current_files[path].get("stable_during_read")
            or not receipts.same_file(file, current_files[path])
        ):
            raise ValueError("Native captured file differs from separate current stat")
        files[path] = file
    images = {path: [] for path in files}
    for row in report["rows"]:
        path = row["path"]
        if not path.startswith("/"):
            continue
        member = Path(path)
        relevant = (
            path in files
            or member.is_relative_to(root)
            or member.name.startswith(("cuda_utils", "__triton_launcher"))
        )
        if not relevant:
            continue
        if row["deleted"] or path not in files:
            raise ValueError("Deleted or uncaptured generated mapping")
        file = files[path]
        if row["inode"] != file["inode"] or (
            row["device_major"],
            row["device_minor"],
        ) != linux_device(file["device"]):
            raise ValueError("Kernel mapping device/inode differs from captured image")
        images[path].append(row)
    if any(not rows for rows in images.values()):
        raise ValueError("Generated image mapping census is incomplete")
    bindings = []
    for load in loads:
        path = load["file"]["resolved_path"]
        rows = images[path]
        for name, export in load["exports"].items():
            native = export["native"]
            if native["path"] != path or any(
                type(native[key]) is not int or native[key] <= 0
                for key in ("address", "image_base")
            ):
                raise ValueError("Native dladdr identity differs from captured image")
            if export["kind"] not in ("function", "static_type"):
                raise ValueError("Unsupported native address kind")
            permission = "x" if export["kind"] == "function" else "r"
            address = [r for r in rows if r["start"] <= native["address"] < r["end"]]
            base = [r for r in rows if r["start"] <= native["image_base"] < r["end"]]
            if (
                len(address) != 1
                or permission not in address[0]["permissions"]
                or len(base) != 1
            ):
                raise ValueError(
                    "Native address or image base has no appropriate mapping"
                )
            bindings.append(
                {
                    "load_index": load["load_index"],
                    "export": name,
                    "address_mapping": address[0]["index"],
                    "base_mapping": base[0]["index"],
                }
            )
    report.update(
        accepted=True,
        images={p: [r["index"] for r in rs] for p, rs in images.items()},
        bindings=bindings,
        current_files=current_files,
    )
    return report
