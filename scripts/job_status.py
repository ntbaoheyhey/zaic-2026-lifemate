"""Compact progress for recorded jobs; tolerate only a torn final JSONL line."""

import argparse
import json
import statistics
from pathlib import Path

from autopilot_state import now, session_state, update_state
from launch_job import active


def complete_rows(path):
    path = Path(path)
    if not path.exists():
        return []
    lines = path.read_bytes().splitlines()
    rows = []
    for i, line in enumerate(lines):
        try:
            row = json.loads(line)
        except (ValueError, UnicodeDecodeError):
            if i == len(lines) - 1:
                break
            raise ValueError("Corrupt non-final progress record") from None
        if not isinstance(row, dict) or "id" not in row:
            raise ValueError("Progress record lacks an ID")
        rows.append(row)
    return rows


def progress(job):
    output = Path(job["output"])
    result = {
        "id": job["id"],
        "pid": job["pid"],
        "worker_pid": job.get("worker_pid"),
        "active": active(job),
    }
    if output.suffix != ".jsonl":
        result["artifact_exists"] = output.exists()
        return result
    pred = complete_rows(output)
    traces = complete_rows(output.with_suffix(".traces.jsonl"))
    paired = 0
    for left, right in zip(pred, traces, strict=False):
        if left["id"] != right["id"]:
            raise ValueError("Prediction/trace progress IDs disagree")
        paired += 1
    meta = output.with_suffix(".run.json")
    total = json.loads(meta.read_text()).get("samples") if meta.exists() else None
    times = [r["elapsed_seconds"] for r in traces[:paired] if "elapsed_seconds" in r]
    result.update(
        {
            "completed": paired,
            "total": total,
            "timeouts": sum(bool(r.get("timed_out")) for r in traces[:paired]),
            "execution_errors": sum(
                bool(r.get("execution_error")) for r in traces[:paired]
            ),
            "eta_seconds": round(max(0, total - paired) * statistics.mean(times))
            if times and total is not None
            else None,
        }
    )
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state", default="outputs/autopilot-state.json")
    p.add_argument("--write-handoff", action="store_true")
    args = p.parse_args()
    state = json.loads(Path(args.state).read_text())
    summaries = [progress(j) for j in state.get("running_jobs", [])]
    print(
        json.dumps(
            {
                "phase": session_state(state).get("phase"),
                "gate_passed": state.get("gate_passed"),
                "jobs": summaries,
                "last_job": session_state(state).get("last_job")
                if not summaries
                else None,
                "dev_b_uses": state.get("dev_b_uses"),
                "validation_uses": state.get("validation_uses"),
            },
            ensure_ascii=False,
        )
    )
    if args.write_handoff:
        handoff = Path("research/lifemate/HANDOFF.md")
        text = handoff.read_text()
        a, b = text.index("## Job đang chạy"), text.index("## Bước vừa xong")
        lines = ["## Job đang chạy"]
        for job, info in zip(state.get("running_jobs", []), summaries, strict=True):
            lines.extend(
                [
                    f"{job['id']}: supervisor PID{job['pid']}, worker PID{job.get('worker_pid')}; active={info['active']}.",
                    f"Snapshot {now()}: {info.get('completed')}/{info.get('total')}, ETA khoảng{info.get('eta_seconds')}s.",
                    f"Log {job['log']}; output {job['output']}; command/identity trong state.",
                ]
            )
        if not summaries:
            lines.append(
                "Không còn job được ghi nhận; kiểm last_job/output trước khi chạy tiếp."
            )
        lines.append(
            "Không sửa src/lifemate hoặc chạy model khác khi job model đang hoạt động."
        )
        text = text[:a] + "\n".join(lines) + "\n" + text[b:]
        if len(text.splitlines()) > 150:
            raise ValueError("Handoff line budget exceeded")
        handoff.write_text(text)
        update_state(
            args.state,
            lambda old: {**old, "progress_snapshot": {"at": now(), "jobs": summaries}},
        )


if __name__ == "__main__":
    main()
