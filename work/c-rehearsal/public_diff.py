"""Label-free public comparisons. All output belongs to analysis-public only."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def rows(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines() if s.strip()]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def call_state(calls):
    """Disjoint descriptive states; an ask is a final ask_missing_info call."""
    if not calls:
        return "empty"
    return "ask" if calls[-1]["name"] == "sys.ask_missing_info" else "act"


def metrics(candidate, reference, groups):
    left = {r["id"]: r["tool_calls"] for r in candidate}
    right = {r["id"]: r["tool_calls"] for r in reference}
    if (
        len(left) != len(candidate)
        or len(right) != len(reference)
        or set(left) != set(right)
        or set(left) != set(groups)
        or set(groups.values()) - {"new_apps", "old_apps_only"}
    ):
        raise ValueError("Comparison requires complete, unique, identical ID sets")

    def group(ids):
        n = len(ids)
        return {
            "samples": n,
            "identical_pct": round(100 * sum(left[i] == right[i] for i in ids) / n, 4)
            if n
            else None,
            "empties": sum(not left[i] for i in ids),
            "asks": sum(
                bool(left[i]) and left[i][-1]["name"] == "sys.ask_missing_info"
                for i in ids
            ),
            "reference_empties": sum(not right[i] for i in ids),
            "empty_to_nonempty": sum(not right[i] and bool(left[i]) for i in ids),
            "nonempty_to_empty": sum(bool(right[i]) and not left[i] for i in ids),
            "mean_calls": round(sum(len(left[i]) for i in ids) / n, 6) if n else None,
            "transitions": {
                f"{before}_to_{after}": sum(
                    call_state(right[i]) == before and call_state(left[i]) == after
                    for i in ids
                )
                for before in ("act", "ask", "empty")
                for after in ("act", "ask", "empty")
            },
        }

    value = group(list(left))
    value["by_group"] = {
        name: group([i for i in left if groups[i] == name])
        for name in ["new_apps", "old_apps_only"]
    }
    return value


def pairwise(files, scored_sha256):
    """Complete symmetric identity matrix, indexed by immutable file bytes.

    Each file has file, sha256 and rows. Multiple paths for the same bytes are
    aliases, not extra candidates. Call-list order matters; JSON object key order
    does not. No state hashes, time values or labels enter the comparison.
    """
    unique = {}
    ids = None
    for item in files:
        calls = {row["id"]: row["tool_calls"] for row in item["rows"]}
        if len(calls) != len(item["rows"]) or not calls:
            raise ValueError("Pairwise input must contain unique, nonempty IDs")
        if ids is None:
            ids = set(calls)
        if set(calls) != ids:
            raise ValueError("Pairwise input must have complete identical ID sets")
        sha = item["sha256"]
        if sha in unique and unique[sha]["calls"] != calls:
            raise ValueError("Conflicting contents under one SHA256")
        unique.setdefault(sha, {"files": [], "calls": calls})["files"].append(
            item["file"]
        )
    table = {sha: {} for sha in unique}
    counts = {sha: {} for sha in unique}
    shas = sorted(unique)
    for position, first in enumerate(shas):
        for second in shas[position:]:
            n = sum(
                unique[first]["calls"][sid] == unique[second]["calls"][sid]
                for sid in ids
            )
            pct = round(100 * n / len(ids), 4)
            table[first][second] = table[second][first] = pct
            counts[first][second] = counts[second][first] = n
    flags = {}
    for sha in shas:
        flags[sha] = []
        for other in shas:
            if other == sha:
                continue
            scored = other in scored_sha256
            threshold = 97 if scored else 80
            if 100 * counts[sha][other] >= threshold * len(ids):
                flags[sha].append(
                    {
                        "file": unique[other]["files"][0],
                        "sha256": other,
                        "identical_pct": table[sha][other],
                        "reference_status": "scored" if scored else "unscored",
                        "threshold_pct": threshold,
                    }
                )
    return table, flags


def validate(path, root, ids):
    candidate = rows(path)
    if [r["id"] for r in candidate] != ids:
        raise ValueError("Output does not match the complete input order")
    if any(
        not re.fullmatch("[a-f0-9]{64}", r.get("state_hash", "")) for r in candidate
    ):
        raise ValueError("Invalid state hash")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "zaic_tools",
            "--split",
            "public_test",
            "--root",
            str(root),
            "--validate",
            str(path.resolve()),
        ],
        cwd=root / "public_test",
        capture_output=True,
        text=True,
        env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
        check=False,
    )
    expected = f"{len(ids)} lines checked, 0 schema errors"
    if result.returncode or result.stdout.strip() != expected:
        raise ValueError(
            "Official kit rejected file; details remain in analysis quarantine"
        )
    return candidate


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--file", type=Path, required=True)
    p.add_argument("--best", type=Path, required=True)
    p.add_argument("--parent", type=Path)
    p.add_argument("--no-cards-twin", type=Path)
    p.add_argument("--no-cards-twin-sha256")
    p.add_argument("--scored", type=Path, action="append", default=[])
    p.add_argument("--trace", type=Path, action="append", default=[])
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    if bool(a.no_cards_twin) != bool(a.no_cards_twin_sha256):
        p.error("The no-cards twin requires both its path and SHA256")
    if a.no_cards_twin and digest(a.no_cards_twin) != a.no_cards_twin_sha256:
        p.error("No-cards twin differs from its supplied SHA256")
    quarantine = Path("outputs/handoff/v22/C/analysis-public").resolve()
    if not a.output.resolve().is_relative_to(quarantine):
        p.error("Public analysis must remain in C/analysis-public")
    root = a.data_root.resolve()
    samples = rows(root / "public_test/public_test.jsonl")
    train_catalog = json.loads((root / "train/train_tools_catalog.json").read_text())
    known = {x["id"] for x in train_catalog["apps"]}
    groups = {
        r["id"]: (
            "new_apps"
            if set(r["context"]["installed_apps"]) - known
            else "old_apps_only"
        )
        for r in samples
    }
    ids = [r["id"] for r in samples]
    candidate = validate(a.file, root, ids)
    best = validate(a.best, root, ids)
    value = metrics(candidate, best, groups)
    value.update(
        file=str(a.file),
        sha256=digest(a.file),
        vs=str(a.best),
        time=datetime.now(timezone.utc).isoformat(),
        leak_check="pass",
        scope="Aggregate label-free analysis; not a training artifact",
        kit_validation=f"{len(ids)} lines checked, 0 schema errors",
    )
    if a.parent:
        parent = validate(a.parent, root, ids)
        value["parent"] = {
            "file": str(a.parent),
            "sha256": digest(a.parent),
            **metrics(candidate, parent, groups),
        }
    if a.no_cards_twin:
        twin = validate(a.no_cards_twin, root, ids)
        value["no_cards_twin"] = {
            "file": str(a.no_cards_twin),
            "sha256": digest(a.no_cards_twin),
            **metrics(candidate, twin, groups),
        }
    traces = [r for path in a.trace for r in rows(path)]
    if traces:
        by_id = {r["id"]: r for r in traces}
        if len(traces) != len(ids) or set(by_id) != set(ids):
            raise ValueError("Trace coverage differs from public input")
        value["over_30s"] = sum(r["elapsed_seconds"] > 30 for r in traces)
        value["max_seconds"] = max(r["elapsed_seconds"] for r in traces)
        value["timing_scope"] = "Source trace hardware, not RTX5090 measurement"
    else:
        value["over_30s"] = None
        value["timing_scope"] = "Not measured: no complete trace set supplied"
    scored = list(dict.fromkeys([a.best] + a.scored))
    value["scored_comparisons"] = []
    for path in scored:
        pct = metrics(candidate, validate(path, root, ids), groups)["identical_pct"]
        value["scored_comparisons"].append({"file": str(path), "identical_pct": pct})
    flags = []
    if (
        any(x["identical_pct"] >= 97 for x in value["scored_comparisons"])
        and a.file != a.best
    ):
        flags.append("not worth a slot")
    if any(
        value.get(reference, {}).get("empties", 0)
        - value.get(reference, {}).get("reference_empties", 0)
        > 10
        for reference in ["parent", "no_cards_twin"]
    ):
        flags.append("possible regression")
    value["note"] = (
        "; ".join(flags) or "No identity or empty-count flag; no score inferred."
    )
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(value, indent=2) + "\n")
    print(
        json.dumps(
            {k: value[k] for k in ["file", "identical_pct", "empties", "asks", "note"]}
        )
    )


if __name__ == "__main__":
    main()
