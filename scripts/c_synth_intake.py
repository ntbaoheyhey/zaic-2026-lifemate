"""Checksum-bound staging and audited source-group splitting for teammate batches."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import sys
import tempfile
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from c_synth_delivery_guard import (
    rejected_replacement,
    require_unchanged_sources,
    source_pins,
)
from c_synth_minimality import redundant_multi_item_reads
from c_synth_text_index import NearTextIndex

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "outputs/handoff/v22"
SYNTH = BASE / "synth"
PACK = SYNTH / "pack-v1"
sys.path.insert(0, str(PACK))
from synthlib import canonical, load_rows, normalize, render, write_rows
from validate_synth import batch

NEW_APPS = {
    "grocery",
    "recipes",
    "parking",
    "public_transit",
    "pantry",
    "train_bus_tickets",
    "ecommerce",
    "event_tickets",
    "stocks",
    "translator",
    "habit_tracker",
}


def now():
    return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validation_pins():
    return {
        str(p.relative_to(ROOT)): sha(p)
        for p in [
            Path(__file__),
            ROOT / "scripts/c_synth_delivery_guard.py",
            ROOT / "scripts/c_synth_minimality.py",
            ROOT / "scripts/c_synth_text_index.py",
            ROOT / "scripts/c_check_no_public_leak.py",
            ROOT / "scripts/c_synth_leak_check.py",
            *sorted(
                p
                for p in PACK.rglob("*")
                if p.is_file() and "__pycache__" not in p.parts
            ),
        ]
    }


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    os.replace(temp, path)


def primary_app(row):
    named = row.get("meta", {}).get("app")
    apps = {c["name"].split(".")[0] for c in row["label"]["tool_calls"]} & NEW_APPS
    if named in NEW_APPS:
        return named
    if not apps:
        apps = set(row["context"]["installed_apps"]) & NEW_APPS
    return min(apps or set(row["context"]["installed_apps"]))


def holdout(rows, count=100, seed=""):
    """Proportional app stratification, at least one per app when feasible."""
    if count < 1 or len(rows) <= count:
        raise ValueError(
            "Need more accepted sources than the holdout size; accumulate batches"
        )
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Source IDs must be unique before splitting")
    groups = defaultdict(list)
    for row in rows:
        groups[primary_app(row)].append(row)
    groups = dict(sorted(groups.items()))
    if len(groups) > count:
        raise ValueError("Holdout is too small to cover every app")
    allocation = {
        app: min(len(group), max(1, int(count * len(group) / len(rows))))
        for app, group in groups.items()
    }
    while sum(allocation.values()) > count:
        app = max(
            (a for a in groups if allocation[a] > 1),
            key=lambda a: allocation[a] - count * len(groups[a]) / len(rows),
        )
        allocation[app] -= 1
    while sum(allocation.values()) < count:
        app = max(
            (a for a in groups if allocation[a] < len(groups[a])),
            key=lambda a: count * len(groups[a]) / len(rows) - allocation[a],
        )
        allocation[app] += 1
    held = set()
    for app, group in sorted(groups.items()):
        # Keep clean/noisy parents AND paired contrast scenarios in one split.
        units = defaultdict(list)
        for row in group:
            units[row.get("meta", {}).get("contrast_group", row["id"])].append(row)
        ordered = sorted(
            units, key=lambda k: hashlib.sha256((seed + k).encode()).hexdigest()
        )
        choices = {0: []}
        for key in ordered:
            size = len(units[key])
            for used, chosen in list(choices.items()):
                if used + size <= allocation[app]:
                    choices.setdefault(used + size, chosen + [key])
        if allocation[app] not in choices:
            raise ValueError(
                "Cannot satisfy app-stratified holdout without splitting a contrast group"
            )
        held.update(r["id"] for key in choices[allocation[app]] for r in units[key])
    return [r for r in rows if r["id"] not in held], [
        r for r in rows if r["id"] in held
    ]


def local_forbidden():
    """Comparison-only memory; nothing from this corpus is sent or trained."""
    from c_synth_leak_check import grams, strings

    data_root = Path(os.environ["LIFEMATE_DATA_ROOT"])
    allowed, observed = set(), set()
    for row in load_rows(data_root / "train/train.jsonl"):
        for text in strings(row):
            allowed.update(grams(text))
    trace_paths = [
        BASE.parents[1] / "kaggle" / job / "collected/public.traces.jsonl"
        for job in (
            "v22b-c1178-wpm-public-p0-01",
            "v22b-c1178-wpm-public-p1-01",
            "v22a-c2-c1178-public-p0-01",
            "v22a-c2-c1178-public-p1-01",
        )
    ]
    for path in trace_paths:
        for row in load_rows(path):
            for segment in row.get("asr_segments", []):
                observed.update(grams(segment["text"]))
    if not allowed or not observed:
        raise ValueError("Leak detector inputs are unavailable")
    from c_check_no_public_leak import build_forbidden, listening_phrases

    specs = [
        data_root / "train/train_tools_catalog.json",
        data_root / "public_test/public_test_tools_catalog.json",
    ]
    sixgrams, _ = build_forbidden(data_root / "train/train.jsonl", specs, trace_paths)
    notes, exclusive = listening_phrases(
        BASE / "C/analysis-public/user-listening-denylist.json",
        data_root / "train/train.jsonl",
        specs,
    )
    return observed - allowed, sixgrams, notes, exclusive


def leak_reason(row, detector):
    from c_check_no_public_leak import scan_text
    from c_synth_leak_check import grams, strings

    eightgrams, sixgrams, notes, exclusive = detector
    for value in strings(row):
        if grams(value) & eightgrams:
            return "PUBLIC_EXCLUSIVE_EIGHTGRAM"
        result = scan_text(value, sixgrams, notes, exclusive)
        if (
            result["public_ids"]
            or result["exclusive_sixgrams"]
            or result["listening_note_exclusive_phrases"]
        ):
            return "STRICT_LEAK_GUARD"
    return None


def reference_texts():
    """Train and existing A training pools only, with their recorded hashes."""
    root = Path(os.environ["LIFEMATE_DATA_ROOT"])
    texts = {normalize(r["audio_text"]) for r in load_rows(root / "train/train.jsonl")}
    registry = BASE / "datasets.json"
    if registry.exists():
        pools = json.loads(registry.read_text())["pools"]
        for name in ("GOLD_ALL", "REPLAY_PUBLIC", "REPLAY_MASKED"):
            info = pools.get(name)
            if not info:
                continue
            path = ROOT / info["messages"]
            if sha(path) != info["messages_sha256"]:
                raise ValueError("Training reference pin changed: " + name)
            for row in load_rows(path):
                text = next(
                    m["content"]
                    for m in reversed(row["messages"])
                    if m["role"] == "user"
                )
                texts.add(normalize(text.removeprefix("YÊU CẦU CUỐI CẦN THỰC HIỆN:\n")))
    return texts


def scenario_key(row):
    """ID-renaming-invariant full environment and label duplicate key."""
    state = row.get("environment", row.get("initial_state", {}))
    actions = row.get("label", {}).get("tool_calls", row.get("reference_calls", []))
    ids = {}

    def inventory(v):
        if isinstance(v, dict):
            if isinstance(v.get("id"), str):
                ids.setdefault(v["id"], f"entity-{len(ids)}")
            for child in v.values():
                inventory(child)
        elif isinstance(v, list):
            for child in v:
                inventory(child)

    inventory(state)

    def rename(v):
        if isinstance(v, str):
            return ids.get(v, v)
        if isinstance(v, list):
            return [rename(x) for x in v]
        if isinstance(v, dict):
            return {k: rename(x) for k, x in v.items()}
        return v

    return hashlib.sha256(
        canonical(rename({"environment": state, "calls": actions})).encode()
    ).hexdigest()


def reference_scenarios():
    manifest = BASE.parent / "v20/g2-accepted-assembly-04/manifest.json"
    result = set()
    if not manifest.exists():
        raise ValueError("Missing REPLAY assembly04 manifest")
    for name, pin in json.loads(manifest.read_text())["assets_sha256"].items():
        if not name.endswith("tasks.json"):
            continue
        path = ROOT / name
        if sha(path) != pin:
            raise ValueError("REPLAY tasks pin changed")
        for task in json.loads(path.read_text()):
            result.add(scenario_key(task))
    return result


def filter_candidates(rows, previous, detector, references, scenarios=()):
    prior_ids = {r["id"] for r in previous}
    prior_scenarios = {scenario_key(r) for r in previous} | set(scenarios)
    within_scenarios = set()
    prior_text = {
        normalize(r[key])
        for r in previous
        for key in ("audio_text", "audio_text_asr")
        if r.get(key)
    }
    prior_index = NearTextIndex(prior_text)
    within_text = set()
    filtered, rejects = [], []
    for row in rows:
        text = normalize(row["audio_text"])
        views = {text}
        if row.get("audio_text_asr"):
            views.add(normalize(row["audio_text_asr"]))
        reason = leak_reason(row, detector)
        if not reason and redundant_multi_item_reads(row):
            reason = "REDUNDANT_MULTI_ITEM_LOOKUP"
        if not reason and (row["id"] in prior_ids or views & prior_text):
            reason = "PRIOR_BATCH_DUPLICATE"
        if not reason and views & within_text:
            reason = "WITHIN_BATCH_VIEW_DUPLICATE"
        if not reason and (
            scenario_key(row) in prior_scenarios
            or scenario_key(row) in within_scenarios
        ):
            reason = "LABEL_INITIAL_STATE_DUPLICATE"
        if not reason and views & references:
            reason = "TRAINING_POOL_DUPLICATE"
        if not reason and prior_index.duplicate(text):
            reason = "PRIOR_BATCH_NEAR_DUPLICATE"
        if reason:
            rejects.append({"id": row["id"], "reason": reason})
        else:
            filtered.append(row)
            within_scenarios.add(scenario_key(row))
            within_text.update(views)
    return filtered, rejects


def log(message):
    p = BASE / "C/synth-intake.md"
    with p.open("a") as stream:
        stream.write(f"\n- {now()} {message}\n")


def stage(args):
    if datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")) >= datetime(
        2026, 11, 15, 8, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")
    ):
        raise ValueError("C12 cutoff reached; do not start a new batch")
    if not re.fullmatch(r"[bc]\d{2,}", args.batch):
        raise ValueError("Batch name must be bNN or cNN")
    if sha(args.input) != args.sha256.lower():
        raise ValueError("Teammate checksum mismatch")
    target = SYNTH / "staged" / args.batch
    if target.exists():
        raise ValueError(
            "Batch already staged; inspect its audit or receipt, do not repeat"
        )
    replaces = getattr(args, "replaces", None)
    replacement = rejected_replacement(BASE, args.batch, replaces)
    prior_source_pins = source_pins(SYNTH)
    if args.input.suffix == ".zip":
        with zipfile.ZipFile(args.input) as archive:
            members = [i for i in archive.infolist() if i.filename.endswith(".jsonl")]
            if args.member:
                members = [i for i in members if i.filename == args.member]
            if len(members) != 1 or members[0].file_size > 50_000_000:
                raise ValueError(
                    "Select exactly one bounded JSONL member with --member"
                )
            # Read bytes only. No paths, scripts or executable content are extracted.
            payload = archive.read(members[0])
    else:
        payload = args.input.read_bytes()
    if len(payload) > 50_000_000:
        raise ValueError("Batch exceeds the local 50 MB intake limit")
    SYNTH.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="intake-parse-", dir=SYNTH) as temp:
        source = Path(temp) / "source.jsonl"
        source.write_bytes(payload)
        rows = load_rows(source)
    results, summary = batch(rows, args.format, jobs=args.jobs)
    accepted = []
    for row, result in zip(rows, results, strict=True):
        if result["pass"]:
            candidate = row if args.format == "teammate" else row["validation_row"]
            if candidate["id"] not in {r["id"] for r in accepted}:
                candidate.setdefault("meta", {})["source"] = (
                    "C" if args.batch.startswith("c") else "S1"
                )
                accepted.append(candidate)
    detector = local_forbidden()
    previous = [
        r
        for path in (SYNTH / "accepted").glob("*-sources.jsonl")
        if path.name != f"{replaces}-sources.jsonl"
        for r in load_rows(path)
    ]
    filtered, extra_rejects = filter_candidates(
        accepted, previous, detector, reference_texts(), reference_scenarios()
    )
    require_unchanged_sources(SYNTH, prior_source_pins)
    target.mkdir(parents=True)
    (target / "source.jsonl").write_bytes(payload)
    candidates = target / "candidates.jsonl"
    write_rows(candidates, filtered)
    rng = random.Random(args.sha256)
    selected = rng.sample(filtered, min(20, len(filtered)))
    write_rows(target / "audit-20.jsonl", selected)
    save(
        target / "audit.json",
        {
            "status": "UNREVIEWED",
            "candidates_sha256": sha(candidates),
            "rows": [
                {"id": r["id"], "fully_right": None, "notes": ""} for r in selected
            ],
        },
    )
    rejects = [
        {
            "line": i + 1,
            "id": row.get("id") if isinstance(row, dict) else None,
            **result,
        }
        for i, (row, result) in enumerate(zip(rows, results, strict=True))
        if not result["pass"]
    ]
    receipt = {
        "batch": args.batch,
        "source": "C" if args.batch.startswith("c") else "S1",
        "time": now(),
        "input_sha256": args.sha256.lower(),
        "checksum_verified_against": "C generation receipt"
        if args.batch.startswith("c")
        else "teammate message or manifest supplied via --sha256",
        "input_name": args.input.name,
        "validation_pins": validation_pins(),
        "prior_source_pins": prior_source_pins,
        "replaces_rejected": replacement,
        "source_sha256": sha(target / "source.jsonl"),
        "validator": summary,
        "candidate_sources": len(filtered),
        "candidates_sha256": sha(candidates),
        "rejected": rejects,
        "additional_rejects": extra_rejects,
        "audit_ids": [r["id"] for r in selected],
        "status": "AWAITING_20_ROW_AUDIT",
        "leak_check": "pass_on_candidates",
    }
    save(target / "stage.json", receipt)
    log(
        f"{args.batch}: checksum verified; {len(rows)} input rows; {len(filtered)} candidates; audit pending. No rows delivered."
    )
    print(
        json.dumps(
            {
                k: v
                for k, v in receipt.items()
                if k not in {"validator", "rejected", "additional_rejects", "audit_ids"}
            },
            ensure_ascii=False,
        )
    )


def finalize(args):
    if not re.fullmatch(r"[bc]\d{2,}", args.batch):
        raise ValueError("Batch name must be bNN or cNN")
    target = SYNTH / "staged" / args.batch
    if (target / "final.json").exists():
        entry = json.loads((target / "final.json").read_text())
        for path_key, hash_key in (("path", "sha256"), ("hold_path", "hold_sha256")):
            if sha(ROOT / entry[path_key]) != entry[hash_key]:
                raise ValueError("Previously delivered artifact changed")
        print(json.dumps({"status": "ALREADY_DELIVERED", "batch": args.batch}))
        return entry
    receipt = json.loads((target / "stage.json").read_text())
    if receipt.get("validation_pins") != validation_pins():
        raise ValueError(
            "Validation implementation changed since staging; restage with a new batch name"
        )
    if receipt.get("source_sha256") != sha(target / "source.jsonl"):
        raise ValueError("Staged source bytes changed")
    require_unchanged_sources(SYNTH, receipt.get("prior_source_pins"))
    replacement = receipt.get("replaces_rejected")
    if replacement and rejected_replacement(
        BASE, args.batch, replacement["batch"]
    ) != replacement:
        raise ValueError("Rejected replacement pin changed")
    candidates = target / "candidates.jsonl"
    if receipt["candidates_sha256"] != sha(candidates):
        raise ValueError("Validated candidate bytes changed")
    audit = json.loads((target / "audit.json").read_text())
    if (
        audit.get("candidates_sha256") != sha(candidates)
        or {r["id"] for r in audit["rows"]} != set(receipt["audit_ids"])
        or len(audit["rows"]) != 20
    ):
        raise ValueError("Audit must cover exactly the selected 20 rows")
    if any(
        type(r.get("fully_right")) is not bool or not r.get("notes")
        for r in audit["rows"]
    ):
        raise ValueError(
            "Every audit row needs an explicit verdict and a written reason"
        )
    correct = sum(r["fully_right"] for r in audit["rows"])
    rows = load_rows(candidates)
    bad_ids = {r["id"] for r in audit["rows"] if not r["fully_right"]}
    if correct < 18:
        notes = {r["id"]: r["notes"] for r in audit["rows"]}
        feedback = [
            "# Synthetic batch feedback",
            f"Audit: {correct}/20 fully right. No training handoff.",
            "Revise the indicated families and return a new checksummed batch.",
        ]
        for row in [r for r in rows if r["id"] in bad_ids][:5]:
            feedback += [
                "",
                f"## {row['id']}",
                notes[row["id"]],
                row["audio_text"],
                canonical(row["label"]["tool_calls"]),
            ]
        feedback += [
            "",
            "Additional validator reasons: "
            + canonical(receipt["validator"]["reason_counts"]),
        ]
        (SYNTH / "incoming" / f"FEEDBACK-{args.batch}.md").write_text(
            "\n".join(feedback) + "\n"
        )
        log(
            f"{args.batch}: audit FAIL {correct}/20; feedback written; no handoff. If a family subset is retained, audit that subset separately."
        )
        raise ValueError("Audit below 18/20; feedback prepared")
    # Known semantic failures are excluded even when the overall audit passes.
    accepted_sources = [r for r in rows if r["id"] not in bad_ids]
    train, held = holdout(accepted_sources, 100, receipt["input_sha256"])
    converted = []
    for row in train:
        converted.append(render(row))
        spoken = [row, *(t for t in row["history"] if t["role"] == "user")]
        if any(
            t.get("audio_text_asr", t["audio_text"]) != t["audio_text"] for t in spoken
        ):
            converted.append(render(row, noisy=True))
    held_rows = [render(r) for r in held]
    detector = local_forbidden()
    if any(leak_reason(row, detector) for row in converted + held_rows):
        raise ValueError("Converted artifact fails the local leak guard")
    require_unchanged_sources(SYNTH, receipt.get("prior_source_pins"))
    destination = SYNTH / "accepted"
    train_path = destination / f"synth-{args.batch}-accepted.jsonl"
    hold_path = destination / args.batch / "synth-hold.jsonl"
    write_rows(train_path, converted)
    write_rows(hold_path, held_rows)
    write_rows(destination / f"{args.batch}-sources.jsonl", accepted_sources)
    # Keep the first probe immutable; each later batch has its own 100-source hold.
    if not (destination / "synth-hold.jsonl").exists():
        write_rows(destination / "synth-hold.jsonl", held_rows)
    clean = sum(r["kind"] == "program" for r in converted)
    entry = {
        "batch": args.batch,
        "source": "C" if args.batch.startswith("c") else "S1",
        "path": str(train_path.relative_to(ROOT)),
        "rows": len(converted),
        "clean": clean,
        "noisy": len(converted) - clean,
        "hold_path": str(hold_path.relative_to(ROOT)),
        "hold_rows": 100,
        "sha256": sha(train_path),
        "hold_sha256": sha(hold_path),
        "audit": f"{correct}/20",
        "leak_check": "pass",
        "time": now(),
        "per_app_sources": dict(Counter(primary_app(r) for r in accepted_sources)),
        "per_family_sources": dict(
            Counter(
                r.get("meta", {}).get("family", "unclassified")
                for r in accepted_sources
            )
        ),
        "per_app_train_sources": dict(Counter(primary_app(r) for r in train)),
        "per_app_hold_sources": dict(Counter(primary_app(r) for r in held)),
        "input_sha256": receipt["input_sha256"],
        "audit_sha256": sha(target / "audit.json"),
        "semantic_reject_ids": sorted(bad_ids),
        "accepted_sources": len(accepted_sources),
        "hold_has_validation_rows": True,
        "replaces_rejected": replacement,
        "row_sources": [
            {
                "id": r["id"],
                "source": receipt.get("source", "S1"),
                "view": r.get("view", "clean"),
                "split": split,
            }
            for split, group in (("train", converted), ("hold", held_rows))
            for r in group
        ],
        "validation_pins_sha256": hashlib.sha256(
            canonical(receipt["validation_pins"]).encode()
        ).hexdigest(),
    }
    handoff = BASE / "C2A.json"
    payload = json.loads(handoff.read_text())
    existing = next(
        (x for x in payload.get("synth_batches", []) if x["batch"] == args.batch), None
    )
    if existing and existing["sha256"] != entry["sha256"]:
        raise ValueError("Existing handoff differs; refuse overwrite")
    if not existing:
        payload.setdefault("synth_batches", []).append(entry)
        payload["updated"] = now()
        save(handoff, payload)
    save(destination / f"synth-{args.batch}-receipt.json", entry)
    save(target / "final.json", entry)
    log(
        f"{args.batch}: delivered {len(converted)} rows ({clean} clean, {len(converted) - clean} noisy); hold100; audit {correct}/20; leak pass."
    )
    print(
        json.dumps(
            {k: v for k, v in entry.items() if k != "row_sources"}, ensure_ascii=False
        )
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    s = sub.add_parser("stage")
    s.add_argument("--input", type=Path, required=True)
    s.add_argument("--batch", required=True)
    s.add_argument("--sha256", required=True)
    s.add_argument("--member")
    s.add_argument("--format", choices=("teammate", "trainer"), default="teammate")
    s.add_argument("--jobs", type=int, default=4)
    s.add_argument(
        "--replaces",
        help="Recover an exact A-rejected batch under a new name; never an accepted one",
    )
    f = sub.add_parser("finalize")
    f.add_argument("--batch", required=True)
    args = p.parse_args()
    (stage if args.action == "stage" else finalize)(args)


if __name__ == "__main__":
    main()
