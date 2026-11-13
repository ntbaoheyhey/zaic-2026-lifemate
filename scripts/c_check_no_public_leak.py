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


def listening_phrases(path, train, specs):
    """Read quarantine-only detector phrases; never export them into ASR inputs."""
    path = Path(path)
    if not path.exists():
        if path.with_name("user-listening-notes.md").exists():
            raise ValueError("Listening notes exist without their scan-only denylist")
        return set(), set()
    payload = json.loads(path.read_text())
    values = payload.get("phrases", [])
    if not values or any(not isinstance(v, str) or not v.strip() for v in values):
        raise ValueError("Listening denylist must contain nonempty phrases")
    phrases = {normalized_text(v) for v in values}
    if "" in phrases:
        raise ValueError("Listening denylist contains an empty normalized phrase")
    allowed = set()
    objects = read_jsonl(train) + [json.loads(Path(p).read_text()) for p in specs]
    for obj in objects:
        for value in strings(obj):
            text = " " + normalized_text(value) + " "
            allowed.update(p for p in phrases - allowed if " " + p + " " in text)
    return phrases, phrases - allowed


def scan_text(text, forbidden, note_phrases=(), exclusive_note_phrases=None):
    # Decode literal Unicode escapes so JSON serialization cannot hide matches.
    decoded = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), text)
    # Only counts/hashes leave the quarantine boundary, never matched strings.
    normalized = " " + normalized_text(decoded) + " "
    note_matches = {p for p in note_phrases if " " + p + " " in normalized}
    exclusive = set(
        note_phrases if exclusive_note_phrases is None else exclusive_note_phrases
    )
    return {
        "public_ids": len(re.findall(r"public_\d+", decoded, flags=re.IGNORECASE)),
        "exclusive_sixgrams": len(grams(decoded) & forbidden),
        "listening_note_phrases": len(note_matches),
        "listening_note_exclusive_phrases": len(note_matches & exclusive),
        "listening_note_train_spec_overlap": len(note_matches - exclusive),
    }


def scan(paths, forbidden, quarantine, note_phrases=(), exclusive_note_phrases=None):
    result = []
    for p in sorted({Path(p) for p in paths}):
        if not p.is_file() or p.resolve().is_relative_to(quarantine.resolve()):
            continue
        if p.suffix.lower() in {".pyc", ".png", ".wav", ".safetensors"}:
            raise ValueError("Binary asset in lane C scan; refuse silent skip")
        data = p.read_bytes()
        text = data.decode("utf-8")
        counts = scan_text(text, forbidden, note_phrases, exclusive_note_phrases)
        # Every note phrase is flagged. Code/tests fail on any note overlap;
        # data also reports pre-existing allowed train/spec vocabulary separately.
        counts["listening_note_violations"] = counts[
            "listening_note_phrases"
            if p.suffix.lower() in {".py", ".js", ".ts", ".sh"}
            else "listening_note_exclusive_phrases"
        ]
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
    p.add_argument(
        "--listening-denylist",
        type=Path,
        default=Path(
            "outputs/handoff/v22/C/analysis-public/user-listening-denylist.json"
        ),
    )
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
    notes, exclusive_notes = listening_phrases(
        args.listening_denylist,
        root / "train/train.jsonl",
        [
            root / "train/train_tools_catalog.json",
            root / "public_test/public_test_tools_catalog.json",
        ],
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
    checked = scan(
        paths,
        forbidden,
        Path("outputs/handoff/v22/C/analysis-public"),
        notes,
        exclusive_notes,
    )
    bad = [
        r
        for r in checked
        if r["public_ids"] or r["exclusive_sixgrams"] or r["listening_note_violations"]
    ]
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "leak_check": "fail" if bad else "pass",
        "public_transcript_count": n,
        "forbidden_sixgram_count": len(forbidden),
        "listening_note_phrase_count": len(notes),
        "listening_note_public_exclusive_phrase_count": len(exclusive_notes),
        "listening_note_overlap_files": sum(
            bool(r["listening_note_phrases"]) for r in checked
        ),
        "listening_note_policy": "Every exact note phrase is flagged, including one-word strings and Unicode-escaped text. Any code/test overlap fails. Data overlap absent from train/specs fails; allowed train/spec overlap is reported separately and never authorizes deriving data from listening notes.",
        "files": checked,
    }
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                "leak_check": report["leak_check"],
                "files": len(checked),
                "violations": len(bad),
                "listening_note_phrases": len(notes),
                "listening_note_overlap_files": report["listening_note_overlap_files"],
            }
        )
    )
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
