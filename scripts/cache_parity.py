"""Run two serial 10-sample train diagnostics and compare exact model outputs."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from lifemate.data import read_jsonl, select_rows
from lifemate.run_io import atomic_json


def outputs_by_step(trace):
    values = {}
    for event in trace.get("trace", []):
        if "model_output" in event:
            step = event["step"]
            if step in values and values[step] != event["model_output"]:
                raise ValueError("Contradictory outputs for one model turn")
            values[step] = event["model_output"]
    return values


def compare(cached, uncached):
    a, b = (
        read_jsonl(str(cached) + ".traces.jsonl"),
        read_jsonl(str(uncached) + ".traces.jsonl"),
    )
    if [r["id"] for r in a] != [r["id"] for r in b] or len(a) != 10:
        raise ValueError("Parity requires the same 10 IDs in order")
    ma = json.loads(Path(str(cached) + ".run.json").read_text())
    mb = json.loads(Path(str(uncached) + ".run.json").read_text())
    for key in ("source_sha256", "dataset_sha256", "selection_sha256", "models"):
        if ma[key] != mb[key]:
            raise ValueError(f"Parity provenance mismatch: {key}")

    def config(meta):
        return {
            k: v
            for k, v in meta["config"].items()
            if k not in {"output", "no_prefix_cache"}
        }

    if config(ma) != config(mb):
        raise ValueError("Parity differs by more than cache/output")
    if ma["config"]["no_prefix_cache"] or not mb["config"]["no_prefix_cache"]:
        raise ValueError("Cache modes incorrectly configured")
    details, total, equal = [], 0, 0
    for left, right in zip(a, b, strict=True):
        x, y = outputs_by_step(left), outputs_by_step(right)
        steps = sorted(x.keys() | y.keys())
        matched = sum(k in x and k in y and x[k] == y[k] for k in steps)
        total += len(steps)
        equal += matched
        details.append(
            {
                "id": left["id"],
                "model_steps": len(steps),
                "equal_steps": matched,
                "exact_outputs": x == y,
                "stops_match": left["stop_reason"] == right["stop_reason"],
            }
        )
    invalid = sum(bool(r.get("timed_out") or r.get("execution_error")) for r in a + b)
    hits = sum(
        e.get("cached_prompt_tokens", 0) > 0
        for r in a
        for e in r.get("trace", [])
        if e.get("cached_prompt_tokens") is not None
    )
    off_hits = sum(
        e.get("cached_prompt_tokens", 0) > 0
        for r in b
        for e in r.get("trace", [])
        if e.get("cached_prompt_tokens") is not None
    )
    predictions_equal = read_jsonl(str(cached) + ".jsonl") == read_jsonl(
        str(uncached) + ".jsonl"
    )
    passed = (
        equal == total
        and total > 0
        and hits > 0
        and off_hits == 0
        and invalid == 0
        and predictions_equal
    )
    return {
        "kind": "train development cache parity; 120s diagnostic budget is not contest latency",
        "passed": passed,
        "samples": 10,
        "compared_steps": total,
        "equal_steps": equal,
        "cached_hit_events": hits,
        "uncached_hit_events": off_hits,
        "invalid_samples": invalid,
        "predictions_identical": predictions_equal,
        "source_sha256": ma["source_sha256"],
        "details": details,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True)
    p.add_argument("--manifest", default="outputs/dev-a-smoke10.json")
    p.add_argument("--model", required=True)
    p.add_argument("--controller", default="baseline")
    p.add_argument("--prefix", required=True)
    p.add_argument("--resume", action="store_true")
    args = p.parse_args()
    rows = select_rows(Path(args.root), "train", args.manifest, "dev-A")
    if len(rows) != 10:
        raise ValueError("Use an explicit manifest of exactly 10 dev-A samples")
    prefixes = []
    for cache in (True, False):
        prefix = Path(args.prefix + ("-cached" if cache else "-uncached"))
        prefixes.append(prefix)
        cmd = [
            sys.executable,
            "-m",
            "lifemate.cli",
            "infer",
            "--root",
            args.root,
            "--manifest",
            args.manifest,
            "--partition",
            "dev-A",
            "--model",
            args.model,
            "--controller",
            args.controller,
            "--backend",
            "mlx",
            "--timeout",
            "120",
            "--output",
            str(prefix) + ".jsonl",
        ]
        if not cache:
            cmd.append("--no-prefix-cache")
        if args.resume and Path(str(prefix) + ".run.json").exists():
            cmd.append("--resume")
        log = Path(str(prefix) + ".log")
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a" if args.resume else "x") as handle:
            result = subprocess.run(
                cmd, check=False, stdout=handle, stderr=subprocess.STDOUT
            )
        print(
            json.dumps(
                {
                    "mode": "cached" if cache else "uncached",
                    "returncode": result.returncode,
                    "log": str(log),
                }
            ),
            flush=True,
        )
        if result.returncode:
            raise SystemExit(result.returncode)
    report = compare(*prefixes)
    target = Path(args.prefix + ".parity.json")
    if target.exists():
        raise ValueError("Parity report exists; preserve it and choose another prefix")
    atomic_json(target, report)
    print(
        json.dumps(
            {k: v for k, v in report.items() if k not in {"source_sha256", "details"}},
            ensure_ascii=False,
        )
    )
    raise SystemExit(0 if report["passed"] else 2)


if __name__ == "__main__":
    main()
