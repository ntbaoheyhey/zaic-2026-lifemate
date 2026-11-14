"""Refresh v25.1 C22 aggregates; never export public rows or inferred scores."""

import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from public_diff import digest, metrics, pairwise, rows, validate

BASE = Path("outputs/handoff/v22")
C = BASE / "C"
QUARANTINE = C / "analysis-public"
DEADLINES = [
    "2026-11-15T07:15:00+07:00",
    "2026-11-15T10:15:00+07:00",
    "2026-11-16T00:00:00+07:00",
    "2026-11-16T06:45:00+07:00",
]


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def table_scores(text, files):
    """Only explicit Public-column scores count; pending thresholds never do."""
    names = {}
    for item in files:
        names.setdefault(Path(item["file"]).name, []).append(item["file"])
    result, header = {}, []
    for line in text.splitlines():
        if not line.startswith("|"):
            header = []
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if any(cell.casefold() in ("public", "user score", "status") for cell in cells):
            header = [cell.casefold() for cell in cells]
            continue
        score_column = next(
            (name for name in ("public", "user score", "status") if name in header),
            None,
        )
        if score_column is None or len(cells) != len(header):
            continue
        value = cells[header.index(score_column)]
        if score_column == "status" and not value.casefold().startswith("scored "):
            continue
        if not re.match(
            r"^(?:scored\s+)?\d+(?:\.\d+)?(?:\s|$|;)", value, re.IGNORECASE
        ):
            continue
        for cell in cells:
            for match in re.findall(
                r"(?:outputs/public/[\w./-]+|[\w.-]+)\.jsonl", cell
            ):
                paths = (
                    [match] if match.startswith("outputs/") else names.get(match, [])
                )
                if len(paths) == 1:
                    result[paths[0]] = (
                        "Explicit score in PUBLIC.md " + score_column + " column"
                    )
    return result


def scored_inventory(bus, files, public_text, result_paths):
    """Rebuild status from explicit score evidence, never comparison membership."""
    scored, evidence = set(), {}
    explicit = table_scores(public_text, files)
    for item in files:
        path, sha = item["file"], item["sha256"]
        if path in explicit:
            # If PUBLIC.md pins this path, require those bytes. Conflicting pins
            # are not silently interpreted as a newly scored replacement file.
            pins = {
                value
                for line in public_text.splitlines()
                if path in line
                for value in re.findall(r"\b[a-f0-9]{64}\b", line)
            }
            if pins and sha not in pins:
                raise ValueError("Scored file differs from its PUBLIC.md pin")
            scored.add(sha)
            evidence[sha] = explicit[path]
    for path in result_paths:
        if not path.exists():
            continue
        for item in rows(path):
            # Require a user-reported metric and exact submitted bytes.
            sha = None
            if item.get("status") == "PUBLIC_SCORE_USER_CONFIRMED" and type(
                item.get("public_score")
            ) in (int, float):
                sha = item.get("submission_sha256")
            elif item.get("metric") in ("public", "public_score") and type(
                item.get("value")
            ) in (int, float):
                origin = " ".join(
                    str(item.get(k, "")) for k in ("source", "score_source")
                )
                if "user" in origin.casefold():
                    sha = item.get("sha256")
            if sha and re.fullmatch(r"[a-f0-9]{64}", sha):
                scored.add(sha)
                evidence[sha] = (
                    str(path) + ": user-confirmed public score with file hash"
                )
    return scored, evidence


def build_snapshot(bus, files, best, groups, scored, evidence, now):
    table, flags = pairwise(files, scored)
    by_sha = {item["sha256"]: item for item in files}
    existing = {item["sha256"]: item for item in bus.get("public_diffs", [])}
    entries = []
    for sha, item in by_sha.items():
        value = dict(existing.get(sha, {}))
        value.update(metrics(item["rows"], best["rows"], groups))
        value.update(
            file=item["file"],
            sha256=sha,
            vs=best["file"],
            vs_sha256=best["sha256"],
            time=value.get("time", now),
            refreshed_at=now,
            leak_check="pass",
            scope="Aggregate label-free analysis; not a training artifact",
            status="scored" if sha in scored else "unscored",
            kit_validation=f"{len(groups)} lines checked, 0 schema errors",
            near_duplicate_of=flags[sha],
        )
        for key in ("parent", "no_cards_twin"):
            reference = value.get(key)
            if reference:
                match = by_sha.get(reference["sha256"])
                if match:
                    value[key] = {
                        **reference,
                        **metrics(item["rows"], match["rows"], groups),
                    }
        for status in ("scored", "unscored"):
            value[status + "_comparisons"] = [
                {
                    "file": other["file"],
                    "sha256": other_sha,
                    "identical_pct": table[sha][other_sha],
                }
                for other_sha, other in by_sha.items()
                if other_sha != sha and (other_sha in scored) == (status == "scored")
            ]
        notes = []
        if sha not in scored and any(
            x["reference_status"] == "scored" for x in flags[sha]
        ):
            notes.append("not worth a slot")
        if sha not in scored and any(
            x["reference_status"] == "unscored" for x in flags[sha]
        ):
            notes.append("near-duplicate unscored file")
        if any(
            value.get(key, {}).get("empties", 0)
            - value.get(key, {}).get("reference_empties", 0)
            > 10
            for key in ("parent", "no_cards_twin")
        ):
            notes.append("possible regression")
        value["note"] = "; ".join(notes + ["No score inferred."])
        entries.append(value)
    metadata = {
        "time": now,
        "schema": "v25.1",
        "leak_check": "pass",
        "samples": len(groups),
        "file_paths": len(files),
        "unique_sha256": len(table),
        "unordered_pairs": len(table) * (len(table) - 1) // 2,
        "best": {key: best[key] for key in ("file", "sha256")},
        "files": {
            sha: {
                "file": item["file"],
                "aliases": [x["file"] for x in files if x["sha256"] == sha],
                "status": "scored" if sha in scored else "unscored",
                "score_evidence": evidence.get(sha),
            }
            for sha, item in by_sha.items()
        },
        "identity": "Complete ordered tool_calls equality aligned by sample ID; ignores time and state_hash.",
        "transitions": "BEST to candidate; empty=no calls, ask=last call sys.ask_missing_info, act=other nonempty calls. All nine disjoint transitions are reported.",
        "thresholds_pct": {"unscored": 80, "scored": 97},
        "deadlines_VN": DEADLINES,
        "scope": "All locally available kit-valid files, including historical unscored files. Lane A retains slot eligibility and selection. No score inferred; no training use.",
    }
    return {
        **bus,
        "updated_at": now,
        "public_diffs": entries,
        "public_pairwise": table,
        "public_pairwise_meta": metadata,
    }


def publish(bus_path, staged, leak_path, expected_sha):
    receipt = json.loads(leak_path.read_text())
    if receipt.get("leak_check") != "pass" or not any(
        Path(item["path"]).resolve() == staged.resolve()
        and item["sha256"] == digest(staged)
        for item in receipt.get("files", [])
    ):
        raise ValueError("Strict leak scan does not cover exact staged handoff bytes")
    with bus_path.with_suffix(".json.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if digest(bus_path) != expected_sha:
            raise ValueError(
                "C2A changed during refresh; retry without overwriting another update"
            )
        os.replace(staged, bus_path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--best", type=Path, required=True)
    parser.add_argument("--public-transcripts", type=Path, nargs="+", required=True)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    now = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat()
    stamp = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).strftime("%Y%m%dT%H%M%S")
    bus_path = BASE / "C2A.json"
    original_sha = digest(bus_path)
    bus = json.loads(bus_path.read_text())
    root = args.data_root.resolve()
    samples = rows(root / "public_test/public_test.jsonl")
    known = {
        app["id"]
        for app in json.loads((root / "train/train_tools_catalog.json").read_text())[
            "apps"
        ]
    }
    groups = {
        r["id"]: "new_apps"
        if set(r["context"]["installed_apps"]) - known
        else "old_apps_only"
        for r in samples
    }
    ids = [row["id"] for row in samples]
    files, excluded = [], []
    for path in sorted(Path("outputs/public").rglob("*.jsonl")):
        sha = digest(path)
        try:
            values = validate(path, root, ids)
            if digest(path) != sha:
                raise ValueError("File changed during validation")
        except (ValueError, KeyError, TypeError) as error:
            excluded.append(
                {"file": str(path), "sha256": sha, "status": type(error).__name__}
            )
            continue
        files.append({"file": str(path), "sha256": sha, "rows": values})
    best = next(
        item for item in files if Path(item["file"]).resolve() == args.best.resolve()
    )
    public_path = BASE / "PUBLIC.md"
    public_sha = digest(public_path)
    scored, evidence = scored_inventory(
        bus,
        files,
        public_path.read_text(),
        [Path("outputs/handoff/v20/RESULTS.jsonl"), BASE / "RESULTS.jsonl"],
    )
    if best["sha256"] not in scored:
        raise ValueError("BEST has no explicit scored-file evidence")
    value = build_snapshot(bus, files, best, groups, scored, evidence, now)
    metadata = value["public_pairwise_meta"]
    metadata.update(
        public_md_sha256=public_sha,
        excluded=excluded,
        source_sha256=digest(Path(__file__)),
        public_input_sha256=digest(root / "public_test/public_test.jsonl"),
        train_catalog_sha256=digest(root / "train/train_tools_catalog.json"),
    )
    staged = C / f"c22-pairwise-{stamp}-handoff.pending.json"
    leak = C / f"c22-pairwise-{stamp}-leak.json"
    metadata["leak_receipt"] = str(leak)
    snapshot = QUARANTINE / f"public-pairwise-{stamp}.json"
    metadata["report"] = str(snapshot)
    for entry in value["public_diffs"]:
        entry["leak_receipt"] = str(leak)
        entry["pairwise_report"] = str(snapshot)
        entry["scored_comparison_count"] = len(entry["scored_comparisons"])
        entry["scored_inventory"] = {
            "count": len(entry["scored_comparisons"]),
            "public_md_sha256": public_sha,
            "scope": "All current kit-valid scored hashes except self; explicit PUBLIC.md and user-confirmed RESULTS evidence only.",
        }
        entry.setdefault("over_30s", None)
        entry.setdefault("timing_scope", "Not measured: no complete trace set supplied")
    write_json(staged, value)
    subprocess.run(
        [
            sys.executable,
            "scripts/c_check_no_public_leak.py",
            "--data-root",
            str(root),
            "--public-transcripts",
            *map(str, args.public_transcripts),
            "--scan",
            str(staged),
            str(
                Path(__file__).relative_to(Path.cwd())
                if Path(__file__).is_absolute()
                else Path(__file__)
            ),
            "work/c-rehearsal/public_diff.py",
            "work/c-rehearsal/test_public_diff.py",
            "work/c-rehearsal/test_refresh_public_diffs.py",
            "--report",
            str(leak),
        ],
        check=True,
    )
    # Recheck every input before publication; never mix partially replaced files.
    if (
        any(digest(Path(item["file"])) != item["sha256"] for item in files)
        or digest(public_path) != public_sha
    ):
        raise ValueError("Public inputs changed during refresh; retry")
    write_json(
        snapshot,
        {
            key: value[key]
            for key in ("public_diffs", "public_pairwise", "public_pairwise_meta")
        },
    )
    if args.publish:
        publish(bus_path, staged, leak, original_sha)
        report = QUARANTINE / "public-diffs.md"
        with report.open("a") as stream:
            stream.write(f"\n## v25.1 pairwise refresh {now}\n\n")
            stream.write(
                f"{len(files)} kit-valid paths; {len(value['public_pairwise'])} distinct hashes; "
                f"{metadata['unordered_pairs']} symmetric pairs. Snapshot: `{snapshot}`. "
                "Transitions are BEST to candidate. Identity never implies score.\n\n"
            )
            stream.write(
                "| File | Status | Identical to BEST | Empty | Final asks | Flags |\n|---|---|---:|---:|---:|---|\n"
            )
            for item in value["public_diffs"]:
                stream.write(
                    f"| {Path(item['file']).name} | {item['status']} | {item['identical_pct']}% | {item['empties']} | {item['asks']} | {item['note']} |\n"
                )
    print(
        json.dumps(
            {
                "published": args.publish,
                "files": len(files),
                "pairs": metadata["unordered_pairs"],
                "scored": sum(
                    x["status"] == "scored" for x in metadata["files"].values()
                ),
                "excluded": len(excluded),
                "snapshot": str(snapshot),
                "leak_check": "pass",
            }
        )
    )


if __name__ == "__main__":
    main()
