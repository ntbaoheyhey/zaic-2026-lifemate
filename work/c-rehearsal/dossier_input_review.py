"""Verify original input receipts without exporting or changing training rows."""

from __future__ import annotations

import base64
import copy
import hashlib
from pathlib import PurePosixPath


def require(condition, message):
    if not condition:
        raise ValueError(message)


def versioned_resources(membership, remote):
    """Bind a single recorded remote version to already verified local bytes."""
    require(membership["job"] == remote["job"], "Resource job differs")
    rows = remote["resources"]
    indexed = {}
    for row in rows:
        version = row["revision"]
        require(str(version).isdigit(), "Non-numeric remote dataset version")
        suffix = "/versions/" + str(version)
        require(row["url"].endswith(suffix), "URL differs from recorded version")
        key = row["url"][: -len(suffix)]
        require(key not in indexed, "Duplicate remote resource")
        require(row["is_private"] is True, "Private resource expected")
        require(
            row["remote_current_version"] == int(version)
            and len(row["remote_versions"]) == 1
            and row["remote_versions"][0]["version"] == int(version)
            and row["remote_versions"][0]["status"] == "Ready",
            "Remote history does not identify one immutable version",
        )
        indexed[key] = row
    result = []
    for local in membership["resources"]:
        require(local["url"] in indexed, "Missing remote resource")
        row = indexed.pop(local["url"])
        require(
            local["files_sha256"] == row["files_sha256"],
            "Remote file membership differs",
        )
        require(
            set(local["selected_files"]) == set(row["selected_files"]),
            "Selected files differ",
        )
        item = copy.deepcopy(local)
        item.update(
            url=row["url"],
            revision=row["revision"],
            version_status="Recorded single remote version bound to local membership",
            metadata_read_at=row["metadata_read_at"],
        )
        result.append(item)
    require(not indexed, "Unexpected remote resource")
    return result


def expanded_input(plan, runtime):
    """Check every decoded byte against both launch and execution evidence."""
    require(plan["job"] == runtime["job"], "Executed job differs")
    require(set(plan["files"]) == set(plan["pins"]), "Plan membership differs")
    decoded = {}
    for name, encoded in plan["files"].items():
        path = PurePosixPath(name)
        require(
            not path.is_absolute() and ".." not in path.parts,
            "Input member escapes the source root",
        )
        raw = base64.b64decode(encoded, validate=True)
        require(
            hashlib.sha256(raw).hexdigest() == plan["pins"][name], "Input pin differs"
        )
        decoded[name] = raw
    require(plan["pins"] == runtime["file_pins"], "Execution membership differs")
    return decoded


def verify_rows(rows, expected, config, official_ids):
    """Compare entire recorded rows and validate their allowed ancestry."""
    ids = [row["id"] for row in rows]
    require(len(ids) == len(set(ids)), "Duplicate training source")
    require(ids == config["source_ids"], "Recorded training order differs")
    excluded = set(config["excluded_ancestry"])
    for row in rows:
        key = row["id"]
        require(key in expected and row == expected[key], "Original row differs")
        parent = row.get("parent_id")
        require(key not in excluded and parent not in excluded, "Heldout ancestry")
        require(
            not any(str(x).startswith(("public_", "private_")) for x in (key, parent)),
            "Test ancestry",
        )
        require(
            (not key.startswith("train_") or key in official_ids)
            and (not parent or parent in official_ids),
            "Unknown train parent",
        )
    return len(rows)
