"""Record newly verified synthetic uploads once, preserving other lanes."""

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ["scripts", "src"]
from autopilot_state import locked
from lifemate.run_io import atomic_json
from v22_results import append_results

bus = Path("outputs/handoff/v22")
records = json.loads((bus / "datasets.json").read_text())["synth_batches"]
previous = [json.loads(line) for line in (bus / "RESULTS.jsonl").read_text().splitlines()]
known = {r["job"] for r in previous if r.get("session") == "A" and r.get("metric") == "synth_intake"}
new = []
for record in records:
    job = "synth-intake-" + record["batch"]
    if job in known:
        continue
    assert record["status"] == "AS1_PASS"
    assert record["private_group_verified"] and record["uploaded_bytes_verified"]
    report = json.loads(Path(record["report"]).read_text())
    row = {
        "session": "A", "job": job, "time": record["passed_at"],
        "checkpoint": None, "arm": "F4syn", "sources_seen": 0,
        "metric": "synth_intake", "value": "pass", "batch": record["batch"],
        "rows": record["rows"], "overlength_dropped": record["overlength_dropped"],
        "distribution": report["distribution"], "report": record["report"],
        "private_group_verified": True, "gpu_jobs_launched": 0,
        "use": "Eligible for the authorized next-batch retry and wave two; launched snapshots remain frozen",
        "timeouts": None, "empty": None, "asr": None, "watchdog": None,
    }
    append_results(bus / "RESULTS.jsonl", [row])
    new.append(record["batch"])

with locked(bus / "A2C.json"):
    data = json.loads((bus / "A2C.json").read_text())
    feedback = data.setdefault("synth_feedback", [])
    acknowledged = set()
    for row in feedback:
        if row.get("status") == "AS1_PASS":
            acknowledged.update(row.get("batches", [row.get("batch")]))
    for record in records:
        if record["batch"] not in acknowledged:
            feedback.append({
                "time": record["passed_at"], "batch": record["batch"],
                "status": "AS1_PASS", "rows": record["rows"],
                "private_group_verified": True, "uploaded_bytes_verified": True,
                "report": record["report"],
                "action": "Accepted for the authorized next-batch retry and wave two; preserve every launched snapshot.",
            })
    data["synth_intake"].update(
        uploaded_batches=[r["batch"] for r in records],
        uploaded_rows=sum(r["rows"] for r in records),
    )
    data["updated_at"] = datetime.now().astimezone().isoformat()
    atomic_json(bus / "A2C.json", data)
print(json.dumps({"measurements_added": new, "uploaded_batches": len(records), "rows": sum(r["rows"] for r in records)}))
