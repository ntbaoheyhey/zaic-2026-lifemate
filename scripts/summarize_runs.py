"""Share aggregate train/dev results without exporting prompts or tool arguments."""

import argparse
import hashlib
import json
import math
import statistics
from collections import Counter
from pathlib import Path


def summarize(path):
    path = Path(path)
    metrics = json.loads(path.read_text())
    prefix = str(path).removesuffix(".metrics.json")
    traces_path = Path(prefix + ".traces.jsonl")
    traces = (
        [json.loads(s) for s in traces_path.read_text().splitlines()]
        if traces_path.exists()
        else []
    )
    times = sorted(t["elapsed_seconds"] for t in traces)
    memories = [t["memory"]["mlx_peak_gib"] for t in traces if t.get("memory")]
    details = metrics["details"]
    selection = hashlib.sha256(
        "\n".join(sorted(d["id"] for d in details)).encode()
    ).hexdigest()
    categories = Counter(
        "missing"
        if d.get("missing")
        else "timeout"
        if d.get("timed_out")
        else "execution_error"
        if d.get("execution_error")
        else "wrong_state"
        if not d["state_match"]
        else "call_mismatch"
        if d["score"] < 1
        else "correct"
        for d in details
    )
    return {
        "run": Path(prefix).name,
        "samples": metrics["samples"],
        "selection_sha256": selection,
        "proxy_score": metrics["score"],
        "score_with_timeouts_and_errors": metrics["score_with_recorded_timeouts"],
        "state_match_rate": metrics["state_match_rate"],
        "timeouts": metrics["timeouts"],
        "timing_scopes": sorted({t.get("timing_scope", "agent-only") for t in traces}),
        "median_seconds": statistics.median(times) if times else None,
        "p95_seconds": times[max(0, math.ceil(len(times) * 0.95) - 1)]
        if times
        else None,
        "max_seconds": max(times) if times else None,
        "mlx_allocator_peak_gib": max(memories) if memories else None,
        "error_categories": dict(categories),
        "stops": dict(Counter(t["stop_reason"] for t in traces)),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("metrics", nargs="+")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    rows = [summarize(p) for p in args.metrics]
    if len({r["selection_sha256"] for r in rows}) != 1:
        raise ValueError("Runs do not evaluate the same sample IDs.")
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "kind": "proxy development results; compare timing scopes explicitly",
                "runs": rows,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
