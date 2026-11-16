"""Apply the unchanged quarantine scanner to an exact F4 dossier snapshot."""

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "dossier", "data-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(repo / "scripts"))
    from c_check_no_public_leak import build_forbidden, listening_phrases, scan

    root, dossier = args.root.resolve(), args.dossier.resolve()
    h = root / "outputs/handoff/v22"
    c = h / "C"
    old = c / "reproduction-dossier"
    old_descriptor = load(old / "reproduction.json")
    old_pin = "11149b1c991b76387e719427c8f1eeb71ff43ca0dda996b1f8fce95659b37e0a"
    if sha(old / "reproduction.json") != old_pin:
        raise ValueError("Inherited exact-source descriptor changed")
    source_review = load(old / "receipts/source-origin-review.json")
    if source_review["status"] != "PASS_REVIEWED_ALLOWED_SOURCE_ORIGIN":
        raise ValueError("Inherited source origin was not cleared")
    cleared = {
        pin
        for s in old_descriptor["stages"]
        for pin in s["source_files_sha256"].values()
    }
    sealed = root / "outputs/release/v24-solution1-c21-013/release.json"
    sealed_pin = "cccec67603e45e56661a3d8818f60d7d8204e1eef847c7691e5725cd65fe313b"
    if sha(sealed) != sealed_pin:
        raise ValueError("S1 source manifest changed")
    tar_review = c / "v26B-s1-tar-final-review.json"
    if (
        sha(tar_review)
        != "33c941182eb56dfd61f36f73a2dc85c749a15bdf6bb9c3eb720cf3ce91dddfb8"
    ):
        raise ValueError("S1 source-content audit changed")
    cleared.update(load(sealed)["source_sha256"].values())
    paths = set(load(c / "analysis-public/dossier-refresh-corpus.json")["paths"])
    paths.update(
        str(p.relative_to(root))
        for p in (root / "outputs/kaggle").rglob("public.traces.jsonl")
    )
    usable, absent, empty = [], [], []
    for name in sorted(paths):
        path = root / name
        if not path.exists():
            absent.append(name)
            continue
        found = False
        with path.open() as stream:
            for line in stream:
                if not line.strip():
                    continue
                row = json.loads(line)
                candidates = row.get("asr_segments", [row] if "text" in row else [])
                if any(isinstance(segment.get("text"), str) for segment in candidates):
                    found = True
                    break
        if found:
            usable.append(path)
        else:
            empty.append(name)
    data = args.data_root
    specs = [
        data / "train/train_tools_catalog.json",
        data / "public_test/public_test_tools_catalog.json",
    ]
    forbidden, count = build_forbidden(data / "train/train.jsonl", specs, usable)
    notes, exclusive = listening_phrases(
        c / "analysis-public/user-listening-denylist.json",
        data / "train/train.jsonl",
        specs,
    )
    files = [p for p in dossier.rglob("*") if p.is_file()]
    checked = scan(files, forbidden, c / "analysis-public", notes, exclusive)
    for row in checked:
        row["path"] = str(Path(row["path"]).relative_to(dossier))
    bad = [
        r
        for r in checked
        if r["public_ids"] or r["exclusive_sixgrams"] or r["listening_note_violations"]
    ]
    unreviewed = [
        r
        for r in bad
        if r["sha256"] not in cleared
        or r["public_ids"]
        or r["exclusive_sixgrams"]
        or r["listening_note_exclusive_phrases"]
    ]
    fresh = [r for r in checked if r["sha256"] not in cleared]
    report = {
        "time": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(),
        "status": "PASS_EXACT_SOURCE_ORIGIN_REUSE"
        if not unreviewed
        else "UNREVIEWED_SOURCE_FINDINGS",
        "strict_scan_verdict": "fail" if bad else "pass",
        "scanner_sha256": sha(repo / "scripts/c_check_no_public_leak.py"),
        "source_bytes_changed": False,
        "scanner_changed": False,
        "source_files_checked": len(checked),
        "strict_findings": len(bad),
        "new_or_unreviewed_findings": unreviewed,
        "inherited_descriptor_sha256": old_pin,
        "inherited_source_review_sha256": sha(
            old / "receipts/source-origin-review.json"
        ),
        "S1_source_manifest_sha256": sealed_pin,
        "S1_source_audit_sha256": sha(tar_review),
        "public_corpus_files": len(usable),
        "public_transcript_count": count,
        "forbidden_sixgram_count": len(forbidden),
        "unavailable_historical_corpus_paths": absent,
        "empty_corpus_paths": empty,
        "fresh_files": [{"path": r["path"], "sha256": r["sha256"]} for r in fresh],
        "files": checked,
        "scope": "Only exact source-content clearance is reused. S1 GPU parity and tar GO are not transferred to S2. Original lexical failures remain reported; raw public phrases never leave quarantine.",
        "model_loaded": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(
        json.dumps(
            {
                k: len(report[k]) if k == "new_or_unreviewed_findings" else report[k]
                for k in (
                    "status",
                    "source_files_checked",
                    "strict_findings",
                    "new_or_unreviewed_findings",
                    "public_corpus_files",
                    "public_transcript_count",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
