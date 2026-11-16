"""Share immutable code, evaluation assets and pools across v22 arm inputs."""

import base64
import copy
import hashlib
import json
import zlib
from collections import defaultdict
from pathlib import Path


def externalize(plan, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    groups = defaultdict(dict)
    retained = {}
    for name, encoded in plan["files"].items():
        content = base64.b64decode(encoded, validate=True)
        if hashlib.sha256(content).hexdigest() != plan["pins"][name]:
            raise ValueError("Shared input content differs from its pin")
        # Segment preparation needs this small entry after staging is removed.
        # Keep it in the sealed control plan so continuations remain self-contained.
        if name == "scripts/v22_worker.py":
            retained[name] = encoded
            continue
        if name.startswith("pools/"):
            group = Path(name).stem
        elif name.startswith(("scripts/", "src/")):
            group = "code"
        else:
            group = "evaluation"
        groups[group][name] = encoded
    result = copy.deepcopy(plan)
    result["files"] = retained
    result["external_assets"] = []
    for group, entries in sorted(groups.items()):
        payload = zlib.compress(json.dumps(entries, sort_keys=True).encode(), 9)
        pin = hashlib.sha256(payload).hexdigest()
        name = f"v22-assets-{group}-{pin[:16]}.zlib"
        target = directory / name
        if target.exists():
            if hashlib.sha256(target.read_bytes()).hexdigest() != pin:
                raise ValueError("An immutable shared input changed")
        else:
            target.write_bytes(payload)
        result["external_assets"].append({"name": name, "sha256": pin})
    return result


def expand_assets(plan, input_root):
    """Self-contained stdlib helper embedded in the sealed notebook bootstrap."""
    import base64
    import hashlib
    import json
    import zlib
    from pathlib import Path

    files = dict(plan["files"])
    for asset in plan.get("external_assets", []):
        name = asset["name"]
        if Path(name).name != name:
            raise ValueError("Shared asset name must be a basename")
        candidates = list(Path(input_root).rglob(name))
        if len(candidates) != 1:
            raise ValueError("Require one mounted copy of each pinned shared asset")
        packed = candidates[0].read_bytes()
        if hashlib.sha256(packed).hexdigest() != asset["sha256"]:
            raise ValueError("Mounted shared asset differs from its pin")
        entries = json.loads(zlib.decompress(packed))
        if set(files).intersection(entries):
            raise ValueError("Shared assets contain duplicate file names")
        files.update(entries)
    if set(files) != set(plan["pins"]):
        raise ValueError("Shared assets do not match the sealed file set")
    for name, encoded in files.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Shared file escapes the worker staging directory")
        raw = base64.b64decode(encoded, validate=True)
        if hashlib.sha256(raw).hexdigest() != plan["pins"][name]:
            raise ValueError("Expanded file differs from its sealed pin")
    return {**plan, "files": files}
