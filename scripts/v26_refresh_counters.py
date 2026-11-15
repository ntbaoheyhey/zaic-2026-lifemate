"""Refresh v26 counters for PUBLIC.md files and atomically update C handoffs."""

from __future__ import annotations

import argparse
import fcntl
import itertools
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from .v26_counters import digest, markdown_header, markdown_row, read_rows
else:
    from v26_counters import digest, markdown_header, markdown_row, read_rows

BASE = Path("outputs/handoff/v22")
REPORTS = BASE / "C/analysis-public/v26-counters"
BASELINE = Path(
    "outputs/public/v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl"
)
REF = [
    Path(
        f"outputs/kaggle/v25a-f4-0163eab2c0-both-01/collected/p{i}/public.traces.jsonl"
    )
    for i in (0, 1)
]


def public_files(text):
    files = set()
    for line in text.splitlines():
        for name in re.findall(
            r"(?<![\w./-])(?:(?:outputs/public|work)/[\w./-]+\.jsonl|[\w.-]+\.jsonl)",
            line,
        ):
            path = (
                Path(name)
                if name.startswith(("outputs/public/", "work/"))
                else Path("outputs/public") / name
            )
            if ".." in path.parts:
                continue
            # Historical prose can abbreviate a filename; only table cells are
            # tracked when a literal path does not exist.
            if path.exists() or line.lstrip().startswith("|"):
                files.add(path)
    return sorted(files | {BASELINE})


def handoff_public_files(bus):
    """Include completed measurement notices even when PUBLIC omits a path."""
    files = set()
    for notice in bus.values():
        if not isinstance(notice, dict):
            continue
        if notice.get("metric") != "public-measurement":
            continue
        name = notice.get("public_file")
        if not isinstance(name, str):
            continue
        path = Path(name)
        if (
            path.suffix == ".jsonl"
            and ".." not in path.parts
            and (path.is_relative_to("outputs/public") or path.is_relative_to("work"))
        ):
            files.add(path)
    return files


def source_traces(public, index):
    validation = public.with_suffix(".validation.json")
    if validation.exists():
        receipt = json.loads(validation.read_text())
        if receipt.get("sha256") != digest(public):
            raise ValueError("Public bytes differ from validation receipt")
        evidence = receipt.get("source_evidence", [])
        if not evidence or any("traces_sha256" not in item for item in evidence):
            raise ValueError("Validation receipt lacks trace hashes")
        paths = []
        for item in evidence:
            matches = index.get(item["traces_sha256"], [])
            if not matches:
                raise ValueError("Pinned trace bytes unavailable")
            trace = matches[0]
            prediction = trace.with_name("public.jsonl")
            if digest(prediction) != item["predictions_sha256"]:
                raise ValueError("Shard predictions differ from validation receipt")
            paths.append(trace)
        return paths, "validation receipt pins prediction and trace SHA256"
    # Older files predate validation sidecars. Accept only an unambiguous exact
    # cover by complete sibling predictions, including each state hash.
    wanted = read_rows([public])
    parts = []
    for sha, paths in index.items():
        trace = paths[0]
        sibling = trace.with_name("public.jsonl")
        if not sibling.exists():
            continue
        rows = read_rows([sibling])
        if all(key in wanted and row == wanted[key] for key, row in rows.items()):
            parts.append((sha, trace, set(rows)))
    covers = []
    for size in (1, 2):
        for candidate in itertools.combinations(parts, size):
            ids = set().union(*(part[2] for part in candidate))
            if ids == set(wanted) and sum(len(part[2]) for part in candidate) == len(
                ids
            ):
                covers.append([part[1] for part in candidate])
    if len(covers) != 1:
        raise ValueError("Historical prediction/trace cover is missing or ambiguous")
    return covers[0], "unique exact sibling-prediction cover, including state hashes"


def hardware_receipts(traces):
    evidence = []
    for trace in traces:
        job = Path(*trace.parts[:3])
        path = job / "launch/attachment.private.json"
        if not path.exists():
            return "unknown", []
        # Never copy account identities from this private receipt.
        value = json.loads(path.read_text())
        shapes = re.findall(r'"machineShape"\s*:\s*"([^"]+)"', json.dumps(value))
        if not shapes or any("t4" not in shape.casefold() for shape in shapes):
            return "unknown", []
        evidence.append({"sha256": digest(path), "machine_shape": shapes[0]})
    return "t4", evidence


def atomic_json(path, value):
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(path)


def update_bus(path, reports, pending, baseline):
    with path.with_suffix(path.suffix + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        bus = json.loads(path.read_text()) if path.exists() else {"session": "C"}
        public_diffs = (
            bus.setdefault("public_diffs", []) if path.name == "C2A.json" else []
        )
        flags = []
        for report in reports:
            metrics = report["counters"]
            delta = (
                metrics["spurious_write_proxy"]
                - baseline["counters"]["spurious_write_proxy"]
            )
            reasons = []
            if delta > 10:
                reasons.append(
                    "spurious_write_proxy increased by more than 10 calls versus F4-final"
                )
            if metrics["timeouts_at_50s_observed"] > 0:
                reasons.append("timeouts@50 is nonzero")
            if reasons:
                flags.append(
                    {
                        "file": report["file"],
                        "sha256": report["sha256"],
                        "delta_spurious": delta,
                        "timeouts_at_50s": metrics["timeouts_at_50s"],
                        "timeouts_at_50s_observed": metrics["timeouts_at_50s_observed"],
                        "reasons": reasons,
                        "report": report["report"],
                    }
                )
            if path.name == "C2A.json":
                entry = next(
                    (
                        entry
                        for entry in public_diffs
                        if entry.get("sha256") == report["sha256"]
                    ),
                    None,
                )
                if entry is None:
                    entry = {"file": report["file"], "sha256": report["sha256"]}
                    public_diffs.append(entry)
                entry["v26_counters"] = {
                    "report": report["report"],
                    "report_sha256": digest(report["report"]),
                    "reference_sha256": baseline["sha256"],
                    "counters": metrics,
                    "delta_spurious": delta,
                    "flags": reasons,
                    "scope": "Label-free diagnostics only",
                }
        bus["v26_counter_flags"] = flags
        bus["v26_counter_pending"] = pending
        bus["spurious_counter"] = {
            "status": "PUBLISHED",
            "path": "scripts/v26_counters.py",
            "worktree_branch": "c-asr",
            "source_sha256": digest(Path(__file__).with_name("v26_counters.py")),
            "usage": "LIFEMATE_DATA_ROOT=<kit-root> python scripts/v26_counters.py <public.jsonl> <trace-p0.jsonl> <trace-p1.jsonl> --ref <F4-trace-p0.jsonl> <F4-trace-p1.jsonl> --hardware t4 --json-out <report.json>",
            "refresh": "LIFEMATE_DATA_ROOT=<kit-root> python scripts/v26_refresh_counters.py",
            "table": str(BASE / "C/v26-counters.md"),
            "baseline_report": baseline["report"],
            "baseline": baseline["counters"],
            "recovery_contract": "One trace event per attempted recovery: controller_recovery={fired:bool, produced_nonempty_list:bool}; an explicit result object may replace produced_nonempty_list. Invalid events fail closed, missing outcomes are counted unknown.",
            "limitations": "Lexical proxy, not error labels. Fixed catalog-description phrases; no public-derived vocabulary. Missing ASR, recovery outcomes, hardware and 50-second watchdog coverage are explicit.",
        }
        bus["updated_at"] = datetime.now(timezone.utc).isoformat()
        atomic_json(path, bus)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-root", type=Path, default=os.environ.get("LIFEMATE_DATA_ROOT")
    )
    args = parser.parse_args()
    if args.data_root is None:
        parser.error("Set LIFEMATE_DATA_ROOT or --data-root")
    REPORTS.mkdir(parents=True, exist_ok=True)
    with (BASE / "C/v26-counter-refresh.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        trace_index = {}
        for path in sorted(Path("outputs/kaggle").rglob("public.traces.jsonl")):
            trace_index.setdefault(digest(path), []).append(path)
        reports, pending = [], []
        tool = Path(__file__).with_name("v26_counters.py")
        table = BASE / "C/v26-counters.md"
        old_table = table.read_text() if table.exists() else ""
        if old_table and markdown_header() not in old_table:
            section = (
                "\n\n## Counters with explicit trace coverage\n\nOutcome-dependent counts are lower bounds when Trace gaps or Proxy unknown is nonzero. Earlier rows are retained as preliminary history.\n\n"
                + markdown_header()
            )
            with table.open("a") as stream:
                stream.write(section)
            old_table += section
        input_digests = [
            digest(args.data_root / name)
            for name in [
                "public_test/public_test.jsonl",
                "public_test/public_test_tools_catalog.json",
                "train/train_tools_catalog.json",
            ]
        ]
        notices = BASE / "D2C.json"
        announced = handoff_public_files(json.loads(notices.read_text()))
        discovered = set(public_files((BASE / "PUBLIC.md").read_text())) | announced
        for public in sorted(discovered):
            try:
                if not public.exists():
                    raise ValueError("Historical table entry has no local public file")
                traces, provenance = source_traces(public, trace_index)
                hardware, receipts = hardware_receipts(traces)
                fingerprint = hashlib_key(
                    [
                        digest(public),
                        *input_digests,
                        digest(tool),
                        digest(__file__),
                        *[digest(path) for path in traces],
                        *[digest(path) for path in REF],
                        hardware,
                    ]
                )
                output = REPORTS / f"{public.stem}-{fingerprint[:16]}.json"
                if not output.exists():
                    command = [
                        sys.executable,
                        str(tool),
                        str(public),
                        *map(str, traces),
                        "--ref",
                        *map(str, REF),
                        "--data-root",
                        str(args.data_root),
                        "--hardware",
                        hardware,
                        "--json-out",
                        str(output),
                    ]
                    result = subprocess.run(
                        command, capture_output=True, text=True, check=False
                    )
                    if result.returncode:
                        # Keep raw diagnostic errors local, not in a cross-lane
                        # handoff that might accidentally contain public values.
                        (REPORTS / "last-command-error.log").write_text(result.stderr)
                        raise ValueError(
                            "Counter refused input; inspect quarantine error log"
                        )
                    report = json.loads(output.read_text())
                    report["trace_provenance"] = provenance
                    report["hardware_receipts"] = receipts
                    atomic_json(output, report)
                report = json.loads(output.read_text())
                reports.append(report)
                if str(output) not in old_table:
                    with table.open("a") as stream:
                        if not old_table:
                            stream.write(
                                "# v26-C label-free counters\n\nFixed reference: F4-final. Counts are diagnostics, not correctness labels. NA means unmeasured. Superseding versions append a new row with a new report fingerprint.\n\n"
                                + markdown_header()
                            )
                        stream.write(markdown_row(report) + "\n")
                    old_table += str(output) + "\n"
            except (ValueError, OSError) as error:
                pending.append(
                    {"file": str(public), "status": "UNMEASURED", "reason": str(error)}
                )
        baseline = next(
            (report for report in reports if report["file"] == str(BASELINE)), None
        )
        if baseline is None:
            raise SystemExit("Baseline counters unavailable; no handoffs published")
        for name in ["C2A.json", "C2D.json"]:
            update_bus(BASE / name, reports, pending, baseline)
        summary = {
            "time": datetime.now(timezone.utc).isoformat(),
            "reports": len(reports),
            "pending": pending,
            "table": str(table),
            "public_md_sha256": digest(BASE / "PUBLIC.md"),
            "measurement_notices_sha256": digest(notices),
        }
        atomic_json(BASE / "C/v26-counter-refresh.json", summary)
        print(json.dumps(summary, indent=2))


def hashlib_key(values):
    import hashlib

    return hashlib.sha256(json.dumps(values).encode()).hexdigest()


if __name__ == "__main__":
    main()
