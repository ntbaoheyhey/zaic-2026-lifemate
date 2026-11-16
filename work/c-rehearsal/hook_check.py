"""Check B's opt-in hook with the real split ToolEnv, writer and watchdog."""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from fixtures import build, dump


def asr_callback(paths):
    first = paths[-1].stem.endswith("0000")
    case = os.environ["C_HOOK_CASE"]
    if first and case == "asr-error":
        raise ValueError("Invented ASR exception")
    if first and case == "asr-sleep":
        time.sleep(40)
    return [
        "Rehearsal first sample." if first else "Rehearsal next sample." for _ in paths
    ]


def llm_callback(messages, max_tokens, deadline, tools=None):
    first = any("first sample" in str(m.get("content")) for m in messages)
    after_call = any(m["role"] == "tool" for m in messages)
    if first and after_call and os.environ["C_HOOK_CASE"] == "llm-sleep":
        time.sleep(40)
    if after_call:
        return "Finished."
    return '<tool_call>{"name":"notes.create","arguments":{"content":"Hook rehearsal."}}</tool_call>'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--kit-root", type=Path, required=True)
    parser.add_argument(
        "--case",
        choices=["normal", "asr-error", "asr-sleep", "llm-sleep"],
        required=True,
    )
    args = parser.parse_args()
    source, directory = args.source.resolve(), args.directory.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "temp").mkdir()
    os.environ.update(
        C_HOOK_CASE=args.case,
        PYTHONDONTWRITEBYTECODE="1",
        TMPDIR=str(directory / "temp"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        HF_DATASETS_OFFLINE="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
    )
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(source / "scripts"), str(source / "src")]
    from v22_release_entrypoint import ReleaseSession
    from v22_release_model import ReleaseSample
    from v22_release_runtime import ReleaseWatchdog

    from lifemate.data import load_runtime

    fixture = build(directory, "layout-private", args.kit_root)
    dump(
        directory / "fixture.json", {k: v for k, v in fixture.items() if k != "states"}
    )
    runtime = load_runtime(Path(fixture["root"]), fixture["split"])
    made = []

    def environment_factory(sample_id):
        made.append(sample_id)
        return runtime.ToolEnv(fixture["split"], sample_id, root=Path(fixture["root"]))

    settings = {
        "root": fixture["root"],
        "split": fixture["split"],
        "config": {
            "controller": "native",
            "timeout": 30,
            "max_steps": 10,
            "max_tokens": 256,
            "context_limit": 16384,
            "min_generation_seconds": 0,
        },
    }
    # This is a short hook-wiring check; the separate full suite tests 30 seconds.
    worker = ReleaseWatchdog(
        functools.partial(ReleaseSample, asr=asr_callback, llm=llm_callback),
        settings,
        environment_factory,
        seconds=1,
        startup=20,
    )
    output = Path(fixture["output"])
    session = ReleaseSession(worker, output, {"cpu_smoke": False}, {})
    session.rows = fixture["rows"]
    session.predict(include_time=True)
    predictions = [json.loads(line) for line in output.read_text().splitlines()]
    traces = [
        json.loads(line)
        for line in output.with_suffix(".traces.jsonl").read_text().splitlines()
    ]
    expected_first_calls = 0 if args.case in {"asr-error", "asr-sleep"} else 1
    validate = subprocess.run(
        [
            sys.executable,
            "-m",
            "zaic_tools",
            "--split",
            fixture["split"],
            "--root",
            fixture["root"],
            "--validate",
            str(output),
        ],
        cwd=Path(fixture["root"]) / fixture["split"],
        capture_output=True,
        text=True,
        check=False,
    )
    checks = {
        "four_fields": all(
            set(p) == {"id", "tool_calls", "state_hash", "time"} for p in predictions
        ),
        "one_environment_per_row": made == [r["id"] for r in fixture["rows"]],
        "ordered_rows": [p["id"] for p in predictions] == made,
        "executed_calls_retained": len(predictions[0]["tool_calls"])
        == expected_first_calls,
        "next_sample_unaffected": len(predictions[1]["tool_calls"]) == 1
        and not traces[1]["timed_out"],
        "short_watchdog": traces[0]["elapsed_seconds"] < 1.5,
        "kit_valid": validate.returncode == 0
        and validate.stdout.strip() == "2 lines checked, 0 schema errors",
        "split_runtime": Path(runtime.__file__)
        .resolve()
        .is_relative_to(Path(fixture["root"])),
    }
    if args.case.endswith("sleep"):
        checks["watchdog_fired"] = traces[0]["watchdog_fired"]
    evidence = {
        "case": args.case,
        "checks": checks,
        "pass": all(checks.values()),
        "watchdog_seconds": 1,
        "scope": "CPU hook wiring, not frozen-source or production timing qualification",
        "source_sha256": {
            str(p.relative_to(source)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [
                source / "scripts/v22_release_model.py",
                source / "scripts/v24_release_rehearsal.py",
            ]
        },
        "model_downloads": 0,
        "data_source": "Program-invented values and train schema/runtime",
    }
    dump(directory / "result/hook-check.json", evidence)
    print(json.dumps(evidence))
    if not evidence["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
