"""Compare the entire independent notebook shard; never replace qualification evidence."""

import json
from pathlib import Path
from statistics import median

from kaggle_common import BUS, atomic_json, load, locked, now, sha
from v24_release_parity import aligned, p30_comparison, p50_comparison, read_rows, timing

ROOT = Path("outputs/release/v24-solution1")
JOBS = {
    "p50": "v24b-s1-p50-p0-01",
    "p30": "v24b-s1-p30-p0-01",
    "notebook": "v24b-s1-notebook-p0-01",
}


def read_phase(mode, job):
    folder = Path("outputs/kaggle") / job / "collected"
    receipt_path = folder / "collection.json"
    if not receipt_path.exists():
        raise SystemExit(f"Awaiting original collection: {job}")
    receipt = load(receipt_path)
    assert receipt["status"] == "COMPLETE_COMPARISON_PENDING"
    assert receipt["mode"] == mode and receipt["shard"] == 0
    assert receipt["seconds"] == (30 if mode == "p30" else 50)
    assert receipt["source_commit"] == load(ROOT / "context/release.json")["source_commit"]
    for name, pin in receipt["files_sha256"].items():
        assert sha(folder / name) == pin, f"Changed evidence: {job}/{name}"
    prediction = Path(receipt["prediction"])
    traces = [json.loads(line) for line in prediction.with_suffix(".traces.jsonl").read_text().splitlines()]
    rows = read_rows(prediction, timed=True)
    aligned(rows, traces, 317)
    return rows, traces, {"collection": str(receipt_path), "sha256": sha(receipt_path)}


def main():
    phases = {mode: read_phase(mode, job) for mode, job in JOBS.items()}
    original, _, _ = phases["p50"]
    production, traces, _ = phases["p30"]
    repeat, _, _ = phases["notebook"]
    original_gate = p30_comparison(original, production, expected=317, traces=traces)
    repeat_gate = p30_comparison(repeat, production, expected=317, traces=traces)
    content = p50_comparison(original, repeat, expected=317)
    paired = []
    for i, (first, later, short) in enumerate(zip(original, repeat, production, strict=True)):
        paired.append({"index": i, "id": first["id"],
                       "original_p50_seconds": first["time"] / 1000,
                       "notebook_p50_seconds": later["time"] / 1000,
                       "p30_seconds": short["time"] / 1000})
    prior_ids = {row["id"] for row in original_gate["unexpected"]}
    report = {
        "time": now().isoformat(), "status": "DIAGNOSTIC_ONLY",
        "source_commit": load(ROOT / "context/release.json")["source_commit"],
        "sample_policy": "All 317 original ordered shard rows, no favourable-row selection",
        "receipts": {k: v[2] for k, v in phases.items()},
        "notebook_content": content,
        "timing": {k: timing(v[0]) for k, v in phases.items()},
        "notebook_to_original_time_ratio_median": median(
            b["time"] / a["time"] for a, b in zip(original, repeat, strict=True) if a["time"] > 0),
        "original_p30_comparison": original_gate,
        "independent_p30_comparison": repeat_gate,
        "original_unexpected_repeat_times": [row for row in paired if row["id"] in prior_ids],
        "all_sample_times": paired,
        "seal_allowed": False,
        "scope": "Independent timing diagnosis. Original qualification FAIL is retained. No inference or gate change.",
    }
    target = ROOT / "parity-evidence/notebook-independent-timing.json"
    if target.exists():
        old = load(target)
        assert {k: v for k, v in old.items() if k != "time"} == {k: v for k, v in report.items() if k != "time"}
        report = old
    else:
        atomic_json(target, report)
    summary = {"time": report["time"], "path": str(target), "sha256": sha(target),
               "notebook_identical": content["identical"], "samples": 317,
               "original_unexpected": len(original_gate["unexpected"]),
               "independent_unexpected": len(repeat_gate["unexpected"]),
               "all_sample_policy": report["sample_policy"], "seal_allowed": False,
               "source_changed": False}
    with locked(BUS / "B2C.json"):
        handoff = load(BUS / "B2C.json")
        handoff["s1_notebook_timing_diagnosis"] = summary
        handoff["updated"] = now().isoformat()
        atomic_json(BUS / "B2C.json", handoff)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
