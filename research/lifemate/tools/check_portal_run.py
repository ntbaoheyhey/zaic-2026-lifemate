"""K5: run the image exactly as the organisers do and check /result/submission.jsonl.

Portal command (official guide §10.1, plus --network none and amd64 on the Mac):
  docker run --rm --platform linux/amd64 --network none \
     -v <DATA_ROOT>:/data:ro -v <EMPTY_RESULT_DIR>:/result IMAGE /bin/bash /code/predict.sh
No extra arguments, no --entrypoint, no env overrides, a NEW empty result dir.

Why: on Sun 15/11 20:55 the portal rejected S1b with "no /result/submission.jsonl
(a regular file, not a symlink) after the container exited". All our local runs had
passed arguments (--split public_test --limit 3 --cpu-smoke); the no-argument
production path had never been run locally.

PASS requires: the container exited (any exit code is reported), the output is a
regular file (not a symlink), one JSON line per input id in input order, keys
id/tool_calls/state_hash/time, tool_calls a list, state_hash a non-empty string,
time a non-negative int.

On the Mac there is no GPU, so the model worker fails and predict.sh's safety net
(ensure_submission.py) must still leave a complete valid file: that is exactly the
property under test. On a GPU host the same command gives real predictions.

Usage:
  python3 -I check_portal_run.py IMAGE DATA_ROOT RESULT_DIR [--timeout 5400] [--json report.json]
DATA_ROOT contains <split>/ folders laid out like the guide. K5b includes both
private_test and public_test; expected IDs come from private_test first.
RESULT_DIR must not exist yet (it is created empty).
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("data_root")
    ap.add_argument("result_dir")
    ap.add_argument("--timeout", type=int, default=5400)
    ap.add_argument("--json")
    a = ap.parse_args()
    data, out = Path(a.data_root).resolve(), Path(a.result_dir).resolve()
    errors, report = (
        [],
        {"image": a.image, "data_root": str(data), "result_dir": str(out)},
    )
    splits = [
        p.name
        for p in data.iterdir()
        if p.is_dir() and (p / f"{p.name}.jsonl").is_file()
    ]
    if not splits:
        errors.append("DATA_ROOT has no <split>/<split>.jsonl")
    else:
        priority = {
            name: index
            for index, name in enumerate(("private_test", "public_test", "train"))
        }
        splits.sort(key=lambda name: (priority.get(name, 3), name))
        report.update(available_splits=splits, selected_split=splits[0])
    out.mkdir(parents=True, exist_ok=False)
    cmd = [
        "docker",
        "run",
        "--rm",
        "--platform",
        "linux/amd64",
        "--network",
        "none",
        "-v",
        f"{data}:/data:ro",
        "-v",
        f"{out}:/result",
        a.image,
        "/bin/bash",
        "/code/predict.sh",
    ]
    report["command"] = cmd
    t0 = time.time()
    log = out.parent / (out.name + ".container.log")
    with open(log, "wb") as fh:
        try:
            proc = subprocess.run(
                cmd, stdout=fh, stderr=subprocess.STDOUT, timeout=a.timeout, check=False
            )
            report["exit_code"] = proc.returncode
        except subprocess.TimeoutExpired:
            errors.append(f"container still running after {a.timeout}s (killed)")
            report["exit_code"] = None
    report.update(seconds=round(time.time() - t0, 1), container_log=str(log))
    sub = out / "submission.jsonl"
    if sub.is_symlink():
        errors.append("submission.jsonl is a symlink")
    elif not sub.is_file():
        errors.append("no regular file /result/submission.jsonl after exit")
    elif splits and not errors:
        ids = [
            json.loads(line)["id"]
            for line in (data / splits[0] / f"{splits[0]}.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        lines = [
            line
            for line in sub.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        report.update(input=len(ids), lines=len(lines))
        if len(lines) != len(ids):
            errors.append(f"{len(lines)} lines for {len(ids)} inputs")
        for n, (line, sid) in enumerate(zip(lines, ids)):
            try:
                r = json.loads(line)
            except Exception as e:  # noqa: BLE001
                errors.append(f"line {n + 1} not JSON: {e}")
                continue
            if set(r) != {"id", "tool_calls", "state_hash", "time"}:
                errors.append(f"line {n + 1} keys {sorted(r)}")
            if r.get("id") != sid:
                errors.append(f"line {n + 1} id {r.get('id')} != input {sid}")
            if not isinstance(r.get("tool_calls"), list):
                errors.append(f"line {n + 1} tool_calls not a list")
            if not isinstance(r.get("state_hash"), str) or not r.get("state_hash"):
                errors.append(f"line {n + 1} empty state_hash")
            t = r.get("time")
            if not isinstance(t, int) or isinstance(t, bool) or t < 0:
                errors.append(f"line {n + 1} bad time {t!r}")
        report["filled_by_safety_net"] = sum(
            1 for l in lines if '"tool_calls": []' in l
        )
    report.update(errors=errors[:50], verdict="PASS" if not errors else "FAIL")
    if a.json:
        Path(a.json).write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
