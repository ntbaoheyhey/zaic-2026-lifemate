"""Comparison-only export audit; no transcript content or detector corpus is exported."""

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, child in value.items():
            yield str(key)
            yield from strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from strings(child)


def grams(text, n=8):
    words = re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold())
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def check(pack, train, transcripts, report):
    allowed, observed = set(), set()
    for line in train.read_text().splitlines():
        for value in strings(json.loads(line)):
            allowed.update(grams(value))
    clips = 0
    for path in transcripts:
        for line in path.read_text().splitlines():
            row = json.loads(line)
            for segment in row.get("asr_segments", []):
                observed.update(grams(segment["text"]))
                clips += 1
    assert allowed and observed and clips
    forbidden = observed - allowed
    files, paths, ids, overlaps = [], 0, 0, 0
    for path in sorted(pack.rglob("*")):
        if not path.is_file() or path == report or "__pycache__" in path.parts:
            continue
        rel = str(path.relative_to(pack))
        text = path.read_text()
        path_violation = int(
            bool(re.search("public|private", rel, re.IGNORECASE))
            and not (rel.startswith("kit/") and path.suffix == ".py")
        )
        id_count = (
            len(re.findall(r"(?:public_|private_)\d", text, re.IGNORECASE))
            if path.suffix != ".py"
            else 0
        )
        if path.suffix == ".jsonl":
            values = [
                v for line in text.splitlines() for v in strings(json.loads(line))
            ]
        elif path.suffix == ".json":
            values = list(strings(json.loads(text)))
        else:
            values = [text]
        hits = (
            set().union(*(grams(value) & forbidden for value in values))
            if values
            else set()
        )
        paths += path_violation
        ids += id_count
        overlaps += len(hits)
        files.append(
            {
                "path": rel,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "path_violations": path_violation,
                "id_occurrences": id_count,
                "exclusive_eightgrams": len(hits),
            }
        )
    result = {
        "status": "PASS" if paths + ids + overlaps == 0 else "FAIL",
        "path_violations": paths,
        "noncode_id_occurrences": ids,
        "exclusive_eightgrams": overlaps,
        "comparison_clips": clips,
        "train_allowlist_only": True,
        "files": files,
    }
    report.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "files"}))
    if result["status"] != "PASS":
        print(
            json.dumps(
                [
                    f
                    for f in files
                    if f["path_violations"]
                    + f["id_occurrences"]
                    + f["exclusive_eightgrams"]
                ]
            )
        )
        raise SystemExit(1)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--pack", type=Path, required=True)
    p.add_argument("--train", type=Path, required=True)
    p.add_argument("--transcripts", type=Path, nargs="+", required=True)
    p.add_argument("--report", type=Path, required=True)
    a = p.parse_args()
    check(a.pack, a.train, a.transcripts, a.report)
