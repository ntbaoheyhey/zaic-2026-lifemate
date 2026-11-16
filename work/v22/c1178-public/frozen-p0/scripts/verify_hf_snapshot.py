"""Verify downloaded files against the exact Hub commit before offline use."""

from __future__ import annotations

import hashlib
from pathlib import Path


def verify_snapshot(directory, info, *, repo_id, revision):
    directory = Path(directory).resolve()
    if info.sha != revision or info.id != repo_id:
        raise ValueError("Hub returned another repository or revision")
    siblings = {s.rfilename: s for s in info.siblings}
    files = {}
    for path in sorted(directory.rglob("*")):
        if not path.is_file() or ".cache" in path.relative_to(directory).parts:
            continue
        relative = path.relative_to(directory).as_posix()
        sibling = siblings.get(relative)
        if sibling is None or not path.resolve().is_relative_to(directory):
            raise ValueError("Unlisted or escaping checkpoint file")
        size = path.stat().st_size
        sha256 = hashlib.sha256()
        blob = hashlib.sha1(f"blob {size}\0".encode())
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                sha256.update(chunk)
                blob.update(chunk)
        lfs = getattr(sibling, "lfs", None)
        if lfs is not None:
            expected = lfs.get("sha256") if isinstance(lfs, dict) else lfs.sha256
            actual = sha256.hexdigest()
        else:
            expected, actual = sibling.blob_id, blob.hexdigest()
        if not expected or actual != expected or sibling.size != size:
            raise ValueError("Checkpoint hash or size differs from pinned Hub metadata")
        files[relative] = sha256.hexdigest()
    if not files or not any(name.endswith(".safetensors") for name in files):
        raise ValueError("Snapshot contains no model tensors")
    return {"repo_id": repo_id, "revision": revision, "files_sha256": files}
