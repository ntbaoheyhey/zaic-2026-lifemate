"""Compare complete K1 audio runs with Mac parity, without rerunning samples."""

import argparse
import json
import math
import statistics
from pathlib import Path


def read_rows(path):
    return [
        json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()
    ]


def arm_report(predictions, traces, reference, ids):
    if len(ids) != 20 or len(set(ids)) != 20:
        raise ValueError(
            "K1 selection requires 20 unique dev-A IDs; smoke cannot select a backend"
        )
    if [p["id"] for p in predictions] != ids or [t["id"] for t in traces] != ids:
        raise ValueError("Incomplete or reordered CUDA run")
    by_id = {row["id"]: row for row in reference}
    if len(by_id) != len(reference) or not set(ids) <= by_id.keys():
        raise ValueError("Mac control is missing or repeats paired IDs")
    latencies = [t["elapsed_seconds"] for t in traces]
    if any(not math.isfinite(t) or t < 0 for t in latencies):
        raise ValueError("Invalid measured latency")
    peaks = [t.get("memory", {}).get("cuda_peak_allocated_gib") for t in traces]
    measured_peaks = [value for value in peaks if value is not None]
    if any(not math.isfinite(v) or v <= 0 for v in measured_peaks):
        raise ValueError("Invalid measured CUDA memory")
    timings = {key: [] for key in ("prefill_seconds", "generate_seconds")}
    for trace in traces:
        for turn in trace.get("trace", []):
            for key, values in timings.items():
                value = turn.get(key)
                if value is not None:
                    if not math.isfinite(value) or value < 0:
                        raise ValueError("Invalid generation timing")
                    values.append(value)
    return {
        "samples": len(ids),
        "p50_seconds": statistics.median(latencies),
        "p95_seconds": sorted(latencies)[math.ceil(0.95 * len(latencies)) - 1],
        "timeouts": sum(bool(t.get("timed_out")) for t in traces),
        "execution_errors": sum(bool(t.get("execution_error")) for t in traces),
        "zero_call_samples": sum(not p["tool_calls"] for p in predictions),
        "peak_cuda_gib": max(measured_peaks) if measured_peaks else None,
        "peak_memory_samples": len(measured_peaks),
        "parity_mac": {
            "ordered_calls_equal": sum(
                p["tool_calls"] == by_id[p["id"]]["tool_calls"] for p in predictions
            ),
            "state_hash_equal": sum(
                p.get("state_hash") is not None
                and p["state_hash"] == by_id[p["id"]].get("state_hash")
                for p in predictions
            ),
        },
        "generation_timing": {
            key: {"measured_turns": len(values), "total_seconds": sum(values)}
            for key, values in timings.items()
        },
        "quality_gate_passed": False,
    }


def verify_paired_metadata(records):
    if not records:
        raise ValueError("At least one completed CUDA arm is required")
    baseline = records[0]
    for record in records[1:]:
        if any(
            record.get(k) != baseline.get(k)
            for k in (
                "models",
                "source_sha256",
                "dataset_sha256",
                "selection_sha256",
                "samples",
            )
        ):
            raise ValueError("CUDA arm provenance differs")
        for key in ("controller", "device", "runtime_sha256", "package_sha256"):
            if record["config"].get(key) != baseline["config"].get(key):
                raise ValueError("CUDA arm GPU/dtype/config differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--mac", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=Path("outputs/dev-ab.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Preserve previous backend reports")
    ids = json.loads(args.manifest.read_text())["partitions"]["dev-A"][:20]
    reference = read_rows(args.mac)
    arms, records = {}, []
    for arm in ("b0-torch", "b1-fast", "b1-fla"):
        prediction = args.results / f"{arm}.jsonl"
        if not prediction.exists():
            continue
        metadata = json.loads(prediction.with_suffix(".run.json").read_text())
        report = arm_report(
            read_rows(prediction),
            read_rows(prediction.with_suffix(".traces.jsonl")),
            reference,
            ids,
        )
        arms[arm] = {**report, "device": metadata["config"]["device"]}
        records.append(metadata)
    verify_paired_metadata(records)
    result = {
        "platform": "kaggle",
        "input_mode": "audio",
        "arms": arms,
        "note": "20-sample K1 diagnostic; K2 152 audio and human-readable parity review remain required",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {"arms": list(arms), "samples_per_arm": 20, "quality_gate_passed": False}
        )
    )


if __name__ == "__main__":
    main()
