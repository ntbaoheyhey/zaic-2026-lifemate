"""Stream an existing Docker save archive without extraction, loading or building."""

from __future__ import annotations

import argparse
import codecs
import gzip
import hashlib
import io
import json
import re
import tarfile
from collections import deque
from pathlib import Path, PurePosixPath

REQUIRED = (
    "code/predict.sh",
    "code/predict_notebook.ipynb",
    "code/start_jupyter.sh",
    "code/training_code/README.md",
)
TEXT_SUFFIXES = {
    ".py",
    ".sh",
    ".json",
    ".jsonl",
    ".md",
    ".txt",
    ".yaml",
    ".yml",
    ".toml",
    ".ipynb",
    ".env",
}
PATTERNS = {
    "host_path": re.compile(rb"/(?:Users|home)/[A-Za-z][^\s\"']+"),
    "email": re.compile(rb"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}"),
    "credential_assignment": re.compile(
        rb"(?i)(?:KAGGLE_KEY|HF_TOKEN|OPENAI_API_KEY|access_token|api_key)[\s\"']*[:=][\s\"']*[A-Za-z0-9_-]{16,}"
    ),
    "test_id": re.compile(rb"\b(?:public|private)_\d{3,}\b"),
}


def safe_name(name):
    path = PurePosixPath(name)
    if ".." in path.parts:
        raise ValueError("Archive path traversal")
    return str(path).lstrip("/")


class Prefixed:
    def __init__(self, head, stream):
        self.head, self.stream = io.BytesIO(head), stream

    def read(self, size=-1):
        first = self.head.read(size)
        return first + self.stream.read(-1 if size < 0 else size - len(first))


def looks_like_text(block):
    """Recognize extensionless text without treating model/binary bytes as prose."""
    sample = block[:8192]
    if not sample or b"\x00" in sample:
        return False
    try:
        decoded = codecs.getincrementaldecoder("utf-8")().decode(sample, final=False)
    except UnicodeDecodeError:
        return False
    return all(character.isprintable() or character in "\t\r\n\f" for character in decoded)


def scan_content(source, *, text=False):
    digest, counts, tail = hashlib.sha256(), {}, b""
    while block := source.read(1024 * 1024):
        digest.update(block)
        if text is None:
            text = looks_like_text(block)
        if text:
            chunk = tail + block
            for label, pattern in PATTERNS.items():
                count = sum(
                    match.end() > len(tail) for match in pattern.finditer(chunk)
                )
                counts[label] = counts.get(label, 0) + count
            tail = chunk[-512:]
    return digest.hexdigest(), {k: v for k, v in counts.items() if v}


def overlay_layers(layers, ordered):
    """Apply whiteouts with a path tree instead of rescanning every prior file."""
    tree, metadata = {}, object()

    def node(parts, *, create=False):
        current = tree
        for part in parts:
            if create:
                current = current.setdefault(part, {})
            else:
                current = current.get(part)
                if current is None:
                    return None
        return current

    for name in ordered:
        changes = layers[name]
        # Whiteouts remove older content, even if listed after current-layer files.
        for entry in changes:
            path = PurePosixPath(entry["path"])
            if not path.name.startswith(".wh."):
                continue
            parent = node(path.parent.parts)
            if parent is None:
                continue
            if path.name == ".wh..wh..opq":
                previous = parent.get(metadata) if path.parent.parts else None
                parent.clear()
                if previous is not None:
                    parent[metadata] = previous
            else:
                parent.pop(path.name[4:], None)
        for entry in changes:
            path = PurePosixPath(entry["path"])
            if path.name.startswith(".wh."):
                continue
            if entry["type"] == "hardlink":
                # Freeze the inode's bytes at creation. A later replacement or
                # whiteout of the target must not change this directory entry.
                target = node(PurePosixPath(safe_name(entry["link"])).parts)
                linked = target.get(metadata, {}) if target is not None else {}
                if linked.get("type") != "file":
                    raise ValueError("Hardlink target is missing or not a regular file")
                entry = {
                    **entry,
                    "type": "file",
                    "size": linked["size"],
                    "sha256": linked["sha256"],
                    "hardlink_target": linked["path"],
                    "content_path": linked.get("content_path", linked["path"]),
                }
            current = node(path.parts, create=True)
            if entry["type"] != "directory":
                current.clear()
            current[metadata] = entry
    final, pending = {}, [tree]
    while pending:
        current = pending.pop()
        entry = current.get(metadata)
        if entry is not None:
            final[entry["path"]] = entry
        pending.extend(value for key, value in current.items() if key is not metadata)
    return final


def resolve_image_path(final, name, *, max_links=40):
    """Resolve container links in metadata only, never in the host filesystem."""
    pending, current, links = deque(name.split("/")), [], 0
    while pending:
        part = pending.popleft()
        if part in {"", "."}:
            continue
        if part == "..":
            if current:
                current.pop()
            continue
        current.append(part)
        entry = final.get("/".join(current), {})
        if entry.get("type") == "symlink":
            links += 1
            if links > max_links:
                raise ValueError("Image link cycle or depth limit")
            target = entry.get("link")
            if not isinstance(target, str) or not target or "\0" in target:
                raise ValueError("Invalid image link target")
            if target.startswith("/"):
                current = []
            else:
                current.pop()
            pending.extendleft(reversed(target.split("/")))
        elif pending and entry and entry.get("type") != "directory":
            raise ValueError("Image path component is not a directory")
    return "/".join(current)


def resolved_entry(final, name):
    try:
        path = resolve_image_path(final, name)
    except ValueError as error:
        return {"resolution_error": str(error), "resolved_path": None}
    return {**final.get(path, {}), "resolved_path": path}


def inspect_archive(stream):
    """Collect per-layer metadata; overlay in manifest order, not tar order."""
    layers, manifest, candidates, skipped, configurations = {}, None, [], [], {}
    with tarfile.open(fileobj=stream, mode="r|") as outer:
        for member in outer:
            name = safe_name(member.name)
            if not member.isfile():
                continue
            content = outer.extractfile(member)
            if name == "manifest.json":
                if member.size > 4_000_000:
                    raise ValueError("Oversized image manifest")
                manifest = json.load(content)
                continue
            if not (
                name.endswith(("/layer.tar", ".json"))
                or name.startswith("blobs/sha256/")
            ):
                continue
            head = content.read(512)
            if head.lstrip().startswith((b"{", b"[")):
                if member.size > 16_000_000:
                    raise ValueError("Oversized image configuration")
                raw = head + content.read()
                pin, counts = scan_content(io.BytesIO(raw), text=True)
                parsed = json.loads(raw)
                if isinstance(parsed, dict) and "rootfs" in parsed:
                    configurations[name] = {
                        "sha256": pin,
                        "architecture": parsed.get("architecture"),
                        "os": parsed.get("os"),
                    }
                if counts:
                    candidates.append(
                        {
                            "layer": None,
                            "path": name,
                            "flags": [],
                            "text_match_counts": counts,
                            "scope": "image_configuration",
                        }
                    )
                continue  # OCI configuration/index; layer order comes from manifest.
            if not (head[257:262] == b"ustar" or head.startswith(b"\x1f\x8b")):
                skipped.append(
                    {"member": name, "reason": "Unrecognized layer encoding"}
                )
                continue
            changes = []
            layer_stream = Prefixed(head, content)
            if head.startswith(b"\x1f\x8b"):
                layer_stream = gzip.GzipFile(fileobj=layer_stream)
            with tarfile.open(fileobj=layer_stream, mode="r|") as layer:
                for entry in layer:
                    path = safe_name(entry.name)
                    changes.append(
                        {
                            "path": path,
                            "size": entry.size,
                            "type": "file"
                            if entry.isfile()
                            else "directory"
                            if entry.isdir()
                            else "symlink"
                            if entry.issym()
                            else "hardlink"
                            if entry.islnk()
                            else "special",
                            "link": entry.linkname
                            if entry.issym() or entry.islnk()
                            else None,
                        }
                    )
                    flags = []
                    if re.search(
                        r"(?:^|/)(?:public_test|private_test)(?:/|\.jsonl$)", path
                    ) or path.endswith(".wav"):
                        flags.append("test_or_audio_file")
                    if path.endswith(
                        ("submission.jsonl", "train-state.pt", "optimizer.pt")
                    ):
                        flags.append("run_output_or_training_state")
                    if PurePosixPath(path).name in {
                        "train.jsonl",
                        "training.jsonl",
                        "gold.jsonl",
                        "messages.jsonl",
                        "scoring.jsonl",
                        "synth-hold.jsonl",
                    }:
                        flags.append("possible_training_data")
                    if PurePosixPath(path).name.lower() in {
                        "kaggle.json",
                        ".env",
                        "credentials.json",
                    }:
                        flags.append("credential_filename")
                    if path.startswith("code/") and re.search(
                        r"(?:^|/)(?:base|base-model|base_model)(?:/|$)", path
                    ):
                        flags.append("possible_base_model_copy")
                    # Build caches and deleted lower layers can retain a base model
                    # even when the final application tree looks correct.
                    if entry.isfile() and (
                        path.endswith((".safetensors", ".gguf", ".onnx"))
                        or re.search(r"(?:^|/)pytorch_model(?:-[^/]+)?\.bin$", path)
                        or (
                            path.endswith((".bin", ".pt", ".pth"))
                            and entry.size >= 100 * 1024 * 1024
                        )
                    ):
                        flags.append("possible_model_weights")
                    counts = {}
                    if entry.isfile():
                        pin, counts = scan_content(
                            layer.extractfile(entry),
                            text=True
                            if PurePosixPath(path).suffix.lower() in TEXT_SUFFIXES
                            else None,
                        )
                        changes[-1]["sha256"] = pin
                    elif entry.issym() or entry.islnk():
                        _, counts = scan_content(
                            io.BytesIO(entry.linkname.encode("utf-8")), text=True
                        )
                    if flags or counts:
                        candidates.append(
                            {
                                "layer": name,
                                "path": path,
                                "flags": flags,
                                "text_match_counts": counts,
                                "sha256": changes[-1].get("sha256"),
                                "size": entry.size,
                                "scope": "code"
                                if path.startswith("code/")
                                else "system_or_vendor",
                            }
                        )
            # Exhaust compressed layers to validate their gzip CRC without extraction.
            while layer_stream.read(1024 * 1024):
                pass
            layers[name] = changes
    if not isinstance(manifest, list) or len(manifest) != 1:
        raise ValueError("Require a single-image Docker save manifest")
    image = manifest[0]
    ordered = image.get("Layers", [])
    if not ordered or any(name not in layers for name in ordered):
        raise ValueError("Image manifest references a missing or uninspected layer")
    final = overlay_layers(layers, ordered)
    required_entries = {name: resolved_entry(final, name) for name in REQUIRED}
    code_root = resolved_entry(final, "code").get("resolved_path")
    for candidate in candidates:
        if code_root and (
            candidate["path"] == code_root
            or candidate["path"].startswith(code_root + "/")
        ):
            candidate["scope"] = "code"
    config = configurations.get(image.get("Config"), {})
    return {
        "manifest": image,
        "layer_count": len(ordered),
        "final_files": final,
        "candidates": candidates,
        "unrecognized_blobs": skipped,
        "image_config": config,
        "image_id": "sha256:" + config["sha256"] if config else None,
        "required": {
            name: entry.get("type") == "file"
            for name, entry in required_entries.items()
        },
        "required_resolution": required_entries,
        "scan_scope": "All image layers including deleted content; text matches are review candidates, not automatic verdicts",
    }


def weight_checks(release, final):
    checks = {}
    for component, model in release["models"].items():
        sizes, pins = model.get("files_bytes", {}), model.get("files_sha256", {})
        for filename in sorted(set(sizes) | set(pins)):
            path = "code/package/models/" + component + "/" + filename
            entry, expected = resolved_entry(final, path), sizes.get(filename)
            checks[path] = {
                "resolved_path": entry.get("resolved_path"),
                "content_path": entry.get("content_path", entry.get("resolved_path")),
                "resolution_error": entry.get("resolution_error"),
                "expected_bytes": expected,
                "actual_bytes": entry.get("size"),
                "expected_sha256": pins.get(filename),
                "actual_sha256": entry.get("sha256"),
                "pass": entry.get("type") == "file"
                and type(expected) is int
                and entry.get("size") == expected
                and pins.get(filename) is not None
                and entry.get("sha256") == pins[filename],
            }
    return checks


def unlisted_weights(candidates, checks):
    """Keep all layer occurrences; a later whiteout does not erase archived bytes."""
    allowed = {
        row.get("content_path", row.get("resolved_path", path)): row.get("expected_sha256")
        for path, row in checks.items()
        if row.get("resolved_path", path) is not None
    }
    return [
        {
            "layer": row["layer"],
            "path": row["path"],
            "sha256": row["sha256"],
            "reason": "unlisted_path"
            if row["path"] not in allowed
            else "different_layer_weight",
        }
        for row in candidates
        if "possible_model_weights" in row["flags"]
        and (
            row["path"] not in allowed
            or row["sha256"] != allowed[row["path"]]
        )
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--expected-md5", required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--release", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to(
        Path("outputs/handoff/v22/C/analysis-public").resolve()
    ):
        parser.error(
            "Raw archive names must remain in C/analysis-public; export only reviewed aggregates"
        )
    if not re.fullmatch(r"[a-fA-F0-9]{32}", args.expected_md5) or not re.fullmatch(
        r"[a-fA-F0-9]{64}", args.expected_sha256
    ):
        parser.error("Supply exact hashes from B's CHECKSUMS.txt")
    md5, sha256 = hashlib.md5(usedforsecurity=False), hashlib.sha256()
    with args.archive.open("rb") as source:
        while chunk := source.read(4 * 1024 * 1024):
            md5.update(chunk)
            sha256.update(chunk)
    with gzip.open(args.archive, "rb") as source:
        report = inspect_archive(source)
        while source.read(1024 * 1024):
            pass  # Validate outer gzip trailer/CRC too.
    release = json.loads(args.release.read_text())
    weights = weight_checks(release, report["final_files"])
    report.update(
        archive_bytes=args.archive.stat().st_size,
        md5=md5.hexdigest(),
        sha256=sha256.hexdigest(),
        md5_matches=md5.hexdigest() == args.expected_md5.lower(),
        sha256_matches=sha256.hexdigest() == args.expected_sha256.lower(),
        gzip_crc="pass",
        weights=weights,
        unlisted_model_weights=unlisted_weights(report["candidates"], weights),
        weights_size_manifest_present=bool(weights)
        and all(type(r["expected_bytes"]) is int for r in weights.values()),
        release_sha256=hashlib.sha256(args.release.read_bytes()).hexdigest(),
        files_extracted=0,
        docker_load_performed=False,
        verdict="NOT_ISSUED_REQUIRES_C23_RUNTIME_AND_MANUAL_REVIEW",
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                key: report[key]
                for key in [
                    "archive_bytes",
                    "layer_count",
                    "md5_matches",
                    "sha256_matches",
                    "required",
                    "verdict",
                ]
            }
        )
    )


if __name__ == "__main__":
    main()
