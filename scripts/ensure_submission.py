"""Safety net run by /code/predict.sh after the main entrypoint, in production only.

Guarantees that /result/submission.jsonl exists after the container exits as a
REGULAR file (never a symlink) with exactly one valid line per input sample, in
input order: {"id", "tool_calls", "state_hash", "time"}.

- If the main run completed, every line is valid and in order: the file is left
  byte-identical (parity preserved).
- Lines the main run produced are kept. Every missing sample gets a fallback line
  from a fresh official ToolEnv (no calls): tool_calls [], its untouched state hash,
  time 0. One ToolEnv per missing sample; completed samples are never re-run.
- If the output is a symlink or not a regular file it is replaced atomically.
- Never raises; logs a one-line JSON summary to stdout. Stdlib only + the split's
  own zaic_tools (imported from /data/<split>/, as the organisers' guide requires).

Usage (predict.sh, only when called without arguments):
  python /code/package/scripts/ensure_submission.py --data /data --output /result/submission.jsonl
"""

import argparse
import json
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

PREFERRED = ("private_test", "public_test", "train")


def find_split(data):
    """Return (split, folder_with_split_jsonl, root_for_ToolEnv)."""
    data = Path(data)
    found = []
    for child in sorted(p for p in data.iterdir() if p.is_dir()):
        if (child / f"{child.name}.jsonl").is_file():
            found.append((child.name, child, data))
    for f in sorted(data.glob("*.jsonl")):
        name = f.stem
        if (data / f"{name}_tools_catalog.json").is_file():
            found.append((name, data, data.parent))
    if not found:
        raise FileNotFoundError(f"no <split>/<split>.jsonl under {data}")
    for want in PREFERRED:
        for item in found:
            if item[0] == want:
                return item
    return found[0]


def read_ids(path):
    ids = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                ids.append(json.loads(line)["id"])
    return ids


def valid(rec):
    return (
        isinstance(rec, dict)
        and set(rec) == {"id", "tool_calls", "state_hash", "time"}
        and isinstance(rec.get("id"), str)
        and isinstance(rec.get("tool_calls"), list)
        and isinstance(rec.get("state_hash"), str)
        and rec["state_hash"] != ""
        and type(rec.get("time")) is int
        and rec["time"] >= 0
    )


def read_existing(output):
    """Records of a readable existing output (through a symlink if needed)."""
    out = {}
    if not output.is_file():
        return out, []
    lines = []
    with open(output, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except Exception:  # noqa: BLE001 - torn last line
                lines.append(None)
                continue
            lines.append(rec)
            if valid(rec) and rec["id"] not in out:
                out[rec["id"]] = rec
    return out, lines


def fallback(split, root, sid, tool_env):
    state = ""
    if tool_env is not None:
        try:
            env = tool_env(split, sid, root=root)
            state = env.get_state_hash() or ""
        except Exception:  # noqa: BLE001
            traceback.print_exc(file=sys.stderr)
    return {"id": sid, "tool_calls": [], "state_hash": state, "time": 0}


def write_atomic(output, records):
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".submission-", dir=str(output.parent))
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    if output.is_symlink() or (output.exists() and not output.is_file()):
        if output.is_dir() and not output.is_symlink():
            os.rename(output, str(output) + ".not-a-file-" + str(time.time_ns()))
        else:
            output.unlink()
    os.replace(tmp, output)
    os.chmod(output, 0o644)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.environ.get("LIFEMATE_DATA_ROOT", "/data"))
    ap.add_argument("--output", default="/result/submission.jsonl")
    a = ap.parse_args()
    output = Path(a.output)
    summary = {"ensure_submission": True}
    try:
        split, folder, root = find_split(a.data)
        ids = read_ids(folder / f"{split}.jsonl")
        summary.update(split=split, input=len(ids))
        existing, raw = read_existing(output)
        complete = (
            output.is_file()
            and not output.is_symlink()
            and len(raw) == len(ids)
            and all(valid(r) and r["id"] == i for r, i in zip(raw, ids))
        )
        if complete:
            summary.update(status="complete-unchanged", kept=len(ids), filled=0)
        else:
            tool_env = None
            try:
                sys.path.insert(0, str(folder))
                from zaic_tools import ToolEnv as tool_env
            except Exception:  # noqa: BLE001
                traceback.print_exc(file=sys.stderr)
            records, filled = [], 0
            for sid in ids:
                rec = existing.get(sid)
                if rec is None:
                    rec = fallback(split, root, sid, tool_env)
                    filled += 1
                else:
                    rec = {
                        k: rec[k]
                        for k in ("id", "tool_calls", "state_hash", "time")
                        if k in rec
                    }
                    rec.setdefault("time", 0)
                records.append(rec)
            write_atomic(output, records)
            summary.update(
                status="repaired",
                kept=len(ids) - filled,
                filled=filled,
                empty_state_hash=sum(1 for r in records if not r["state_hash"]),
            )
    except Exception as error:  # noqa: BLE001 - last line of defence, never crash
        traceback.print_exc(file=sys.stderr)
        summary.update(status="error", error=repr(error)[:300])
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    ok = (
        output.is_file()
        and not output.is_symlink()
        and summary.get("status") != "error"
        and not summary.get("empty_state_hash")
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
