"""Fail closed on public IDs or public-exclusive six-grams in lane C outputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from c_asr_common import normalized_text, read_jsonl, strings


def grams(text):
    tokens = normalized_text(text).split()
    return {tuple(tokens[i : i + 6]) for i in range(len(tokens) - 5)}


def build_forbidden(train, specs, public):
    allowed = set()
    for row in read_jsonl(train):
        for s in strings(row):
            allowed.update(grams(s))
    for p in specs:
        for s in strings(json.loads(Path(p).read_text())):
            allowed.update(grams(s))
    observed = set()
    count = 0
    for p in public:
        rows = read_jsonl(p)
        ts = [
            seg["text"]
            for row in rows
            for seg in row.get("asr_segments", [row] if "text" in row else [])
            if isinstance(seg.get("text"), str)
        ]
        if not ts:
            raise ValueError("Public transcript file has no usable transcript records")
        count += len(ts)
        for s in ts:
            observed.update(grams(s))
    if not count or not allowed:
        raise ValueError("Missing nonempty train/spec/public corpus; guard cannot pass")
    return observed - allowed, count


def scan_text(text, forbidden):
    # Decode literal Unicode escapes so JSON serialization cannot hide matches.
    decoded = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), text)
    # Only counts/hashes leave the quarantine boundary, never matched strings.
    return {
        "public_ids": len(re.findall(r"public_\d+", decoded, flags=re.IGNORECASE)),
        "exclusive_sixgrams": len(grams(decoded) & forbidden),
    }


def scan(paths, forbidden, quarantine):
    result = []
    for p in sorted({Path(p) for p in paths}):
        if not p.is_file() or p.resolve().is_relative_to(quarantine.resolve()):
            continue
        if p.suffix.lower() in {".pyc", ".png", ".wav", ".safetensors"}:
            raise ValueError("Binary asset in lane C scan; refuse silent skip")
        data = p.read_bytes()
        text = data.decode("utf-8")
        counts = scan_text(text, forbidden)
        result.append(
            {"path": str(p), "sha256": hashlib.sha256(data).hexdigest(), **counts}
        )
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--public-transcripts", type=Path, nargs="+", required=True)
    p.add_argument("--scan", type=Path, nargs="*")
    p.add_argument("--report", type=Path, required=True)
    args = p.parse_args()
    root = args.data_root
    forbidden, n = build_forbidden(
        root / "train/train.jsonl",
        [
            root / "train/train_tools_catalog.json",
            root / "public_test/public_test_tools_catalog.json",
        ],
        args.public_transcripts,
    )
    paths = args.scan
    if paths is None:
        changed = subprocess.check_output(
            ["git", "diff", "--name-only", "HEAD"], text=True
        ).splitlines()
        new = subprocess.check_output(
            ["git", "ls-files", "--others", "--exclude-standard"], text=True
        ).splitlines()
        paths = [
            Path(s)
            for s in changed + new
            if s.startswith(("scripts/", "src/", "tests/"))
        ]
        paths += list(Path("scripts").glob("c_*.py"))
        paths += list(Path("tests").glob("test_c_*.py"))
        paths += list(Path("src/lifemate").glob("c_*.py"))
        paths += [
            p
            for p in Path("outputs/handoff/v22/C").rglob("*")
            if p.is_file()
            and not p.is_relative_to(Path("outputs/handoff/v22/C/analysis-public"))
            and p != args.report
            and "__pycache__" not in p.parts
        ]
        paths += [Path("outputs/handoff/v22") / n for n in ["C2A.json", "C2B.json"]]
    checked = scan(paths, forbidden, Path("outputs/handoff/v22/C/analysis-public"))
    bad = [r for r in checked if r["public_ids"] or r["exclusive_sixgrams"]]
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "leak_check": "fail" if bad else "pass",
        "public_transcript_count": n,
        "forbidden_sixgram_count": len(forbidden),
        "files": checked,
    }
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                "leak_check": report["leak_check"],
                "files": len(checked),
                "violations": len(bad),
            }
        )
    )
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
