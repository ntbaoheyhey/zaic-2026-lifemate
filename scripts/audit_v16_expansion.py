"""Local-only R3/R4 source and request dedup; never authorize B3 training."""

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from prepare_training_partition import normalize, trigrams, validate_manifests

PANELS = ("H150", "dev-A", "dev-B", "validation", "public")
THRESHOLD = 0.8  # Existing training-partition rule; never tuned on evaluation.


def read_rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audit(pools, train, original, panels):
    if set(panels) != set(PANELS):
        raise ValueError("All five evaluation panels are required")
    if len(train) != len({r["id"] for r in train}):
        raise ValueError("Duplicate source metadata")
    by_id = {r["id"]: r for r in train}
    allowed = set(original["partitions"]["train"])
    exact, inverted, grams, texts = defaultdict(set), defaultdict(set), {}, {}
    panel_ids, coverage = {}, {}
    for panel, rows in panels.items():
        ids = [r["id"] for r in rows]
        if not ids or len(ids) != len(set(ids)):
            raise ValueError("Empty panel or duplicate evaluation IDs")
        panel_ids[panel] = set(ids)
        coverage[panel] = {"samples": len(rows), "text_available": 0}
        for row in rows:
            text = row.get("audio_text")
            if not isinstance(text, str) or not text.strip():
                continue
            text = normalize(text)
            if not text:
                raise ValueError("Empty normalized evaluation request")
            key = (panel, row["id"])
            coverage[panel]["text_available"] += 1
            texts[key], grams[key] = text, trigrams(text)
            exact[text].add(key)
            for gram in grams[key]:
                inverted[gram].add(key)
    excluded, members = defaultdict(set), defaultdict(list)
    for pool, rows in pools.items():
        seen = set()
        for row in rows:
            sid = row["source_id"]
            if row["id"] in seen or sid not in by_id or sid not in allowed:
                raise ValueError("Duplicate trajectory or non-train source")
            seen.add(row["id"])
            members[sid].append((pool, row["id"]))
            for panel, ids in panel_ids.items():
                if sid in ids:
                    excluded[sid].add((panel, "source_id"))
            # Audit both the parent request and transformed request so an entity
            # swap cannot hide a source-family duplicate.
            for raw in (by_id[sid]["audio_text"], row["item"]["request"]):
                text = normalize(raw)
                if not text:
                    raise ValueError("Empty normalized training request")
                current = trigrams(text)
                candidates = set(exact.get(text, ()))
                for gram in current:
                    candidates.update(inverted.get(gram, ()))
                for key in candidates:
                    same = text == texts[key]
                    union = current | grams[key]
                    score = len(current & grams[key]) / len(union) if union else 0
                    if same or score > THRESHOLD:
                        excluded[sid].add((key[0], "exact" if same else "near"))
    details = [
        {
            "source_id": sid,
            "reasons": sorted(reasons),
            "trajectories": len(members[sid]),
        }
        for sid, reasons in sorted(excluded.items())
    ]
    eligible = {
        pool: [r["id"] for r in rows if r["source_id"] not in excluded]
        for pool, rows in pools.items()
    }
    complete = all(v["samples"] == v["text_available"] for v in coverage.values())
    return (
        {
            "coverage": coverage,
            "threshold_strictly_greater_than": THRESHOLD,
            "scope": "Original and augmented current requests; NFC/casefold word trigrams plus exact equality and source identity",
            "sources": len(members),
            "excluded_sources": len(excluded),
            "input_trajectories": {k: len(v) for k, v in pools.items()},
            "eligible_trajectories": {k: len(v) for k, v in eligible.items()},
            "text_audit_complete": complete,
            "training_authorized": False,
            "limitations": [
                "No labels, tool targets or final states are compared",
                "Missing public text fails completeness; audio-only IDs cannot establish near-text exclusion",
                "Request dedup is not semantic equivalence or a model-quality result",
                "B3 still requires a B arm to beat A0 H150 by10Nov and the training cutoff",
            ],
        },
        details,
        eligible,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("r3", "r4", "train", "original", "dev-ab", "h150", "public", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--public-text", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Preserve prior audit; choose a new output directory")
    original = json.loads(args.original.read_text())
    dev_ab = json.loads(args.dev_ab.read_text())
    if sha(args.train) != original["dataset_sha256"]:
        raise ValueError("Training source differs from frozen split")
    train = [
        {"id": r["id"], "audio_text": r["audio_text"]} for r in read_rows(args.train)
    ]
    by_id = {r["id"]: r for r in train}
    validate_manifests(original, dev_ab, by_id)
    h150 = json.loads(args.h150.read_text())["ids"]
    if len(h150) != 150 or not set(h150) <= set(original["partitions"]["train"]):
        raise ValueError("Frozen H150 membership is invalid")
    public = [{"id": r["id"]} for r in read_rows(args.public)]
    if len(public) != 634:
        raise ValueError("Expected full public634")
    if args.public_text:
        supplied = read_rows(args.public_text)
        if [r["id"] for r in supplied] != [r["id"] for r in public]:
            raise ValueError("Public text coverage/order mismatch")
        public = [{"id": r["id"], "audio_text": r["audio_text"]} for r in supplied]
    panels = {
        "H150": [by_id[sid] for sid in h150],
        **{
            p: [by_id[sid] for sid in dev_ab["partitions"][p]]
            for p in ("dev-A", "dev-B")
        },
        "validation": [by_id[sid] for sid in original["partitions"]["validation"]],
        "public": public,
    }
    report, details, eligible = audit(
        {"R3": read_rows(args.r3), "R4": read_rows(args.r4)}, train, original, panels
    )
    report["hashes"] = {
        k: sha(v) for k, v in vars(args).items() if k != "output" and v is not None
    }
    args.output.mkdir(parents=True)
    for name, value in (("report.json", report), ("eligible-ids.json", eligible)):
        (args.output / name).write_text(json.dumps(value, indent=2) + "\n")
    (args.output / "excluded.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in details)
    )
    print(json.dumps(report))


if __name__ == "__main__":
    main()
