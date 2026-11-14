"""Verify exact source ancestry and permitted-corpus witnesses without editing inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def pinned(path, expected):
    path = Path(path)
    require(not path.is_symlink(), "Source must not be a symlink")
    data = path.read_bytes()
    require(sha(data) == expected, "File pin differs")
    return data


def match_hashes(data, phrases, normalize):
    text = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), data.decode())
    normalized = " " + normalize(text) + " "
    return {key for key, phrase in phrases.items() if " " + phrase + " " in normalized}


def check_witness(witness, phrase, assets, normalize):
    require(witness["asset"] in assets, "Unapproved witness asset")
    objects = assets[witness["asset"]]
    value = objects[witness["object_index"]]
    for key in witness["json_location"]:
        value = value[key]
    require(isinstance(value, str), "Witness is not a string")
    require(sha(value.encode()) == witness["value_sha256"], "Witness hash differs")
    require(" " + phrase + " " in " " + normalize(value) + " ", "Witness lacks match")


def check_coverage(actual, expected):
    require(len(actual) == len(set(actual)), "Duplicate source finding")
    require(set(actual) == set(expected), "Source finding membership differs")


def verify(repo, root, data_root):
    sys.path.insert(0, str(repo / "scripts"))
    from c_asr_common import normalized_text

    bus = root / "outputs/handoff/v22"
    c = bus / "C"
    merge_path = bus / "v24B-s1-merge-source-provenance.json"
    historical_path = bus / "v24B-s1-historical-source-provenance.json"
    context_path = bus / "A-source-provenance/original-source-context.json"
    merge, historical, context = map(load, [merge_path, historical_path, context_path])
    for item, pairs in [
        (merge, [("strict_review_receipt", "strict_review_sha256")]),
        (
            historical,
            [
                ("ancestry_receipt", "ancestry_sha256"),
                ("strict_scan_receipt", "strict_scan_sha256"),
                ("allowed_corpus_receipt", "allowed_corpus_receipt_sha256"),
            ],
        ),
    ]:
        for path_key, pin_key in pairs:
            pinned(root / item[path_key], item[pin_key])
    denylist = c / "analysis-public/user-listening-denylist.json"
    pinned(denylist, merge["denylist_sha256"])
    phrases = {
        sha(normalized_text(v).encode()): normalized_text(v)
        for v in load(denylist)["phrases"]
    }
    allowed = {
        "train/train.jsonl",
        "train/train_tools_catalog.json",
        "public_test/public_test_tools_catalog.json",
    }
    require(
        {r["path_relative_to_data_root"] for r in merge["allowed_corpus_files"]}
        == allowed,
        "Allowed corpus membership differs",
    )
    assets = {}
    for row in merge["allowed_corpus_files"]:
        name = row["path_relative_to_data_root"]
        raw = pinned(data_root / name, row["sha256"])
        assets[name] = (
            [json.loads(line) for line in raw.splitlines() if line.strip()]
            if name.endswith(".jsonl")
            else [json.loads(raw)]
        )

    def git_bytes(ref):
        return subprocess.check_output(["git", "-C", str(repo), "show", ref])

    merge_scan = load(root / merge["strict_review_receipt"])
    blocked = {r["path"]: r["sha256"] for r in merge_scan["blocked_files"]}
    check_coverage([r["path"] for r in merge["files"]], blocked)
    merge_results = []
    for row in merge["files"]:
        require(row["sha256"] == blocked[row["path"]], "Finding pin differs")
        raw = pinned(bus / "v24B-s1-merge-source" / row["path"], row["sha256"])
        require(
            raw == git_bytes(merge["source_commit"] + ":" + row["git_path"]),
            "Frozen Git source differs",
        )
        matches = match_hashes(raw, phrases, normalized_text)
        check_coverage(
            [x["normalized_phrase_sha256"] for x in row["matched_phrases"]], matches
        )
        for item in row["matched_phrases"]:
            key = item["normalized_phrase_sha256"]
            original = git_bytes(item["commit"] + ":" + row["git_path"])
            require(
                sha(original) == item["source_blob_sha256"], "Original Git pin differs"
            )
            lines = original.decode().splitlines()
            require(item["source_lines"], "Missing original source location")
            for number in item["source_lines"]:
                require(
                    key
                    in match_hashes(
                        lines[number - 1].encode(), phrases, normalized_text
                    ),
                    "Original source location differs",
                )
            require(item["allowed_corpus_witnesses"], "Missing permitted witness")
            for witness in item["allowed_corpus_witnesses"]:
                check_witness(witness, phrases[key], assets, normalized_text)
        merge_results.append(
            {
                "path": row["path"],
                "sha256": row["sha256"],
                "matched_hashes": sorted(matches),
                "verified": True,
            }
        )

    scan = load(root / historical["strict_scan_receipt"])
    findings = {}
    for row in scan["files"]:
        require(
            not any(
                row[k]
                for k in [
                    "public_ids",
                    "exclusive_sixgrams",
                    "listening_note_exclusive_phrases",
                ]
            ),
            "Exclusive source evidence cannot be adjudicated by overlap",
        )
        if row["listening_note_violations"]:
            name = row["path"].split("/stages/", 1)[1]
            findings[name] = row["sha256"]
    historical_results = []
    for row in historical["entries"]:
        raw = git_bytes(row["git_blob"])
        require(sha(raw) == row["sha256"], "Historical Git blob differs")
        for commit in row["matching_historical_commits"]:
            require(
                git_bytes(commit["commit"] + ":" + row["relative_path"]) == raw,
                "Historical commit differs",
            )
        matches = match_hashes(raw, phrases, normalized_text)
        check_coverage(row["matched_phrase_hashes"], matches)
        require(
            set(row["allowed_corpus_witnesses"]) == matches, "Witness coverage differs"
        )
        for key, witnesses in row["allowed_corpus_witnesses"].items():
            require(witnesses, "Missing historical witness")
            for witness in witnesses:
                check_witness(witness, phrases[key], assets, normalized_text)
        check_coverage(
            [x["stage"] for x in row["stage_occurrences_verified"]], row["stages"]
        )
        for stage in row["stages"]:
            name = stage + "/" + row["relative_path"]
            require(findings.get(name) == row["sha256"], "Historical finding differs")
            pinned(c / "reproduction-source-review/stages" / name, row["sha256"])
            historical_results.append(
                {
                    "path": name,
                    "sha256": row["sha256"],
                    "matched_hashes": sorted(matches),
                    "verified": True,
                }
            )
    check_coverage([r["path"] for r in historical_results], findings)
    check_coverage(
        [(r["relative_path"], r["sha256"]) for r in context["entries"]],
        [(r["relative_path"], r["sha256"]) for r in historical["entries"]],
    )
    contexts = []
    for row in context["entries"]:
        require(
            sha(git_bytes(row["commit"] + ":" + row["relative_path"])) == row["sha256"],
            "Context source differs",
        )
        for item in row["original_context"]:
            raw = git_bytes(item["git_ref"])
            require(
                sha(raw) == item["sha256"] and len(raw) == item["bytes"],
                "Contemporaneous evidence differs",
            )
            contexts.append({"git_ref": item["git_ref"], "sha256": item["sha256"]})
    return {
        "time": datetime.now(timezone.utc).isoformat(),
        "status": "PASS_EXACT_SOURCE_AND_ALLOWED_WITNESS_VERIFICATION",
        "merge_files": merge_results,
        "historical_files": historical_results,
        "historical_versions": len(historical["entries"]),
        "context_evidence": contexts,
        "receipt_sha256": {
            p.name: sha(p.read_bytes())
            for p in [merge_path, historical_path, context_path]
        },
        "scanner_sha256": sha(
            (repo / "scripts/c_check_no_public_leak.py").read_bytes()
        ),
        "source_bytes_changed": False,
        "scanner_changed": False,
        "strict_scan_verdict": "fail",
        "automatic_source_clearance": False,
        "scope": "Exact original bytes, complete finding coverage and allowed witnesses verified. "
        "Content origin is a separate reviewer decision; no raw detector text is exported.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["repo", "root", "data-root", "report"]:
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.repo, args.root, args.data_root)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: len(result[k])
                for k in ["merge_files", "historical_files", "context_evidence"]
            }
        )
    )


if __name__ == "__main__":
    main()
