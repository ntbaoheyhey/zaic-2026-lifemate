"""Read exact per-layer regex candidates without extracting or importing payloads."""

import argparse
import gzip
import hashlib
import json
import re
import sys
import tarfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "c-rehearsal"))
from tar_inspect import PATTERNS, Prefixed, safe_name


def sha(data):
    return hashlib.sha256(data).hexdigest()


def evidence(data):
    matches = {}
    for label, pattern in PATTERNS.items():
        rows = []
        for m in pattern.finditer(data):
            a = max(data.rfind(b"\n", 0, m.start()) + 1, m.start() - 120)
            b = data.find(b"\n", m.end())
            b = min(len(data) if b == -1 else b, m.end() + 160)
            context = data[a:b].decode("utf-8", "replace")
            value = m.group().decode("utf-8", "replace")
            if label == "credential_assignment":
                token = re.search(r"[A-Za-z0-9_-]{16,}$", value).group()
                symbolic = bool(re.fullmatch(r"[a-z_]+", token))
                value = value.replace(token, token if symbolic else "<REDACTED>")
                context = context.replace(token, token if symbolic else "<REDACTED>")
            rows.append({"line": data.count(b"\n", 0, m.start()) + 1,
                         "match": value, "context": context})
        if rows:
            matches[label] = rows
    return matches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    args = parser.parse_args()
    repo = args.repo.resolve()
    folder = repo / "outputs/handoff/v22/C/analysis-public"
    raw_path = folder / "v26B-s1-tar-independent-raw.json"
    raw = json.loads(raw_path.read_text())
    out = folder / "v26B-s1-tar-candidate-content-review.json"
    assert not out.exists()
    selected = {(x["layer"], x["path"]): x for x in raw["candidates"]
                if not x["flags"]}
    found, constraints = [], []
    archive = repo / raw["archive"]
    before = archive.stat()
    with gzip.open(archive, "rb") as stream:
        with tarfile.open(fileobj=stream, mode="r|") as outer:
            for member in outer:
                name = safe_name(member.name)
                if not member.isfile():
                    continue
                if (None, name) in selected:
                    data = outer.extractfile(member).read()
                    found.append({**selected[(None, name)], "content_sha256": sha(data),
                                  "matches": evidence(data)})
                if name not in raw["manifest"]["Layers"]:
                    continue
                source = outer.extractfile(member)
                head = source.read(512)
                source = Prefixed(head, source)
                if head.startswith(b"\x1f\x8b"):
                    source = gzip.GzipFile(fileobj=source)
                with tarfile.open(fileobj=source, mode="r|") as layer:
                    for entry in layer:
                        path = safe_name(entry.name)
                        key = (name, path)
                        if not entry.isfile() or (key not in selected and path != "opt/lifemate/gate-constraints.txt"):
                            continue
                        data = layer.extractfile(entry).read()
                        if key in selected:
                            candidate = selected[key]
                            assert sha(data) == candidate["sha256"]
                            matches = evidence(data)
                            counts = {k: len(v) for k, v in matches.items()}
                            assert counts == candidate["text_match_counts"], (path, counts)
                            found.append({**candidate, "content_sha256": sha(data), "matches": matches})
                        if path == "opt/lifemate/gate-constraints.txt":
                            constraints.append({"layer": name, "path": path, "sha256": sha(data),
                                                "bytes": len(data), "text": data.decode(),
                                                "matches": evidence(data)})
                print(json.dumps({"layer_reviewed": name, "candidate_versions_found": len(found)}), flush=True)
        while stream.read(1024 * 1024):
            pass
    after = archive.stat()
    assert (before.st_size, before.st_mtime_ns, before.st_ino) == (after.st_size, after.st_mtime_ns, after.st_ino)
    assert len(found) == len(selected)
    assert constraints[-1]["sha256"] == raw["final_files"]["opt/lifemate/gate-constraints.txt"]["sha256"]
    report = {
        "time": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(),
        "raw_report_sha256": sha(raw_path.read_bytes()), "archive_sha256": raw["sha256"],
        "exact_candidate_versions_read": len(found), "candidates": found,
        "extra_constraints_versions": constraints,
        "matched_files_by_category": dict(Counter(k for x in found for k in x["matches"])),
        "all_expected_candidate_hashes_match": True, "archive_unchanged": True,
        "scope": "Exact archive bytes including superseded/deleted vendor files; all regex matches retained for classification. Four known model-weight entries were already fully hashed by the raw audit and are not read here.",
        "files_extracted": 0, "models_loaded": 0, "script_sha256": sha(Path(__file__).read_bytes()),
    }
    with out.open("x") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print(json.dumps({"report": str(out.relative_to(repo)), "sha256": sha(out.read_bytes()),
                      "candidates": len(found), "constraint_versions": len(constraints)}), flush=True)


if __name__ == "__main__":
    main()
