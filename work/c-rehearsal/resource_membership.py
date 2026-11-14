"""Verify staged dataset membership against upload and executed-input receipts."""

from __future__ import annotations

import argparse
import ast
import base64
import hashlib
import json
import zlib
from datetime import datetime, timezone
from pathlib import Path


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(uploads, staging, plan_path, notebook, provenance, metadata):
    plan = read(plan_path)
    runtime = read(provenance)
    refs = read(metadata)["dataset_sources"]
    require(len(set(refs)) == len(refs), "Duplicate attached resource")
    upload_rows = list(read(uploads)["datasets"].values())
    locations = {}
    for path in Path(staging).glob("*/dataset-metadata.json"):
        ref = read(path)["id"]
        if ref in refs:
            locations.setdefault(ref, []).append(path.parent)
    assets = {row["name"]: row["sha256"] for row in plan["external_assets"]}
    require(len(assets) == len(plan["external_assets"]), "Duplicate selected asset")
    needed = set(assets) | {"v22-plan.zlib", "v22-worker.py"}
    mounted = {}
    resources = []
    for ref in refs:
        rows = [row for row in upload_rows if row["ref"] == ref]
        require(len(rows) == 1, "Resource has no unique upload receipt")
        require(len(locations.get(ref, [])) == 1, "Resource staging is ambiguous")
        row, folder = rows[0], locations[ref][0]
        require(not folder.is_symlink(), "Symlink resource staging")
        pins = row["pins"]
        require(
            {p.name for p in folder.iterdir()} == set(pins) | {"dataset-metadata.json"},
            "Staged resource differs from uploaded file membership",
        )
        sizes = {}
        for name, expected in pins.items():
            require(Path(name).name == name, "Resource member is not a basename")
            path = folder / name
            require(
                path.is_file() and not path.is_symlink(), "Nonregular resource file"
            )
            require(digest(path) == expected, "Staged resource hash changed")
            sizes[name] = path.stat().st_size
            if name in needed:
                require(
                    name not in mounted, "Selected file has multiple mounted copies"
                )
                mounted[name] = path
        require(sum(sizes.values()) == row["bytes"], "Upload byte count changed")
        resources.append(
            {
                "url": "https://www.kaggle.com/datasets/" + ref,
                "revision": None,
                "version_status": "OPEN: upload receipt does not record a dataset version",
                "files_sha256": pins,
                "files_bytes": sizes,
                "selected_files": sorted(set(pins) & needed),
                "metadata_sha256": digest(folder / "dataset-metadata.json"),
                "upload_time": row["time"],
                "private_group_access": "Recorded by upload receipt; not rechecked live",
            }
        )
    require(set(mounted) == needed, "Selected input missing from attached resources")
    raw_plan = zlib.decompress(mounted["v22-plan.zlib"].read_bytes())
    require(
        raw_plan == Path(plan_path).read_bytes(), "Control plan differs from snapshot"
    )
    code = "\n".join("".join(c.get("source", [])) for c in read(notebook)["cells"])
    constants = {
        node.value
        for node in ast.walk(ast.parse(code))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    require(
        {
            digest(plan_path),
            digest(mounted["v22-plan.zlib"]),
            digest(mounted["v22-worker.py"]),
        }.issubset(constants),
        "Notebook does not contain the exact plan and worker pins",
    )
    expanded = {}

    def add(entries):
        for name, encoded in entries.items():
            relative = Path(name)
            require(
                not relative.is_absolute() and ".." not in relative.parts,
                "Expanded input path escapes staging",
            )
            require(name not in expanded, "Expanded input contains a duplicate member")
            actual = hashlib.sha256(
                base64.b64decode(encoded, validate=True)
            ).hexdigest()
            require(actual == plan["pins"].get(name), "Expanded input hash changed")
            expanded[name] = actual

    add(plan["files"])
    asset_counts = {}
    for name, expected in assets.items():
        require(digest(mounted[name]) == expected, "Selected asset pin differs")
        entries = json.loads(zlib.decompress(mounted[name].read_bytes()))
        add(entries)
        asset_counts[name] = len(entries)
    require(expanded == plan["pins"], "Expanded inputs differ from sealed file set")
    require(runtime["file_pins"] == expanded, "Runtime input provenance differs")
    require(runtime["job"] == plan["job"], "Runtime job differs")
    for key in ["pool_pins", "arm"]:
        require(
            runtime[key] == plan["config"][key],
            "Runtime training configuration differs",
        )
    return {
        "time": datetime.now(timezone.utc).isoformat(),
        "status": "PASS_LOCAL_MEMBERSHIP_VERSION_OPEN",
        "job": plan["job"],
        "resources": resources,
        "expanded_files": len(expanded),
        "asset_member_counts": asset_counts,
        "evidence_sha256": {
            key: digest(path)
            for key, path in {
                "uploads": uploads,
                "plan": plan_path,
                "notebook": notebook,
                "runtime_provenance": provenance,
                "kernel_metadata": metadata,
            }.items()
        },
        "scope": (
            "Local staged bytes match the recorded upload memberships and the exact "
            "executed input hashes. No remote version, live access, source clearance, "
            "leak verdict, training rerun or final-model selection is established. "
            "Expanded data was hashed in memory and is not copied into this receipt."
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in [
        "uploads",
        "staging",
        "plan",
        "notebook",
        "provenance",
        "metadata",
        "output",
    ]:
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    result = verify(
        args.uploads,
        args.staging,
        args.plan,
        args.notebook,
        args.provenance,
        args.metadata,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(
        json.dumps(
            {
                "status": result["status"],
                "resources": len(result["resources"]),
                "expanded_files": result["expanded_files"],
            }
        )
    )


if __name__ == "__main__":
    main()
