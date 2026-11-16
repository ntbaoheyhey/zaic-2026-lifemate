"""Upload one AS.1-passing batch privately and pin its immutable dataset."""

import argparse
import hashlib
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--report", type=Path, required=True)
args = parser.parse_args()
report_path = args.report
report = json.loads(report_path.read_text())
assert report["status"] == "LOCAL_PASS_PENDING_PRIVATE_UPLOAD"
assert report["rendered_examples"] == 5 and report["hold_rows"] == 100
directory = report_path.parent
for name, pin in report["files_sha256"].items():
    assert hashlib.sha256((directory / name).read_bytes()).hexdigest() == pin

# Reuse the existing private/group-sharing uploader without its launch loop.
source = Path("work/v22/upload-wave1-inputs.py").read_text()
prefix = source.split("\nshared = Path(prepared['shared_assets'])\n", 1)
assert len(prefix) == 2
exec(compile(prefix[0], "existing-private-input-upload", "exec"))

# The default SDK sends an entire large JSONL in one unbounded request.
# Resume the same signed upload in bounded chunks; do not change its bytes.
import runpy

api.upload_complete = runpy.run_path("work/v23a/chunked-upload.py")["upload_complete"]
api.MAX_UPLOAD_RESUME_ATTEMPTS = 3

import sys

sys.path[:0] = ["scripts", "src"]
from autopilot_state import locked
from lifemate.run_io import atomic_json

files = [directory / name for name in ("messages.jsonl", "training.jsonl", "synth-hold.jsonl")]
ref = upload("synth-" + report.get("dataset_batch", report["batch"]), files)
# Verify actual account access and uploaded bytes, beyond IAM metadata.
readback = directory / "private-readback"
readback.mkdir(exist_ok=True)
for path in files:
    api.dataset_download_file(ref, path.name, path=readback, quiet=True, unzip=True)
    assert sha(readback / path.name) == report["files_sha256"][path.name]
with api.build_kaggle_client() as client:
    actual = metadata(client, {"kind": "datasets", "ref": ref})
    assert actual["isPrivate"] and actual["currentVersionNumber"] == 1
record = {
    "batch": report["batch"], "dataset_batch": report.get("dataset_batch", report["batch"]),
    "status": "AS1_PASS", "passed_at": now(),
    "dataset_ref": ref, "version": 1, "private_group_verified": True,
    "uploaded_bytes_verified": True, "rows": report["rows"],
    "input_sha256": report["input_sha256"],
    "messages": str(directory / "messages.jsonl"),
    "training": str(directory / "training.jsonl"),
    "hold": str(directory / "synth-hold.jsonl"),
    "files_sha256": report["files_sha256"],
    "report": str(report_path), "report_sha256": sha(report_path),
    "overlength_dropped": len(report["overlength_dropped"]),
}
with locked(bus / "datasets.json"):
    data = load(bus / "datasets.json")
    entries = data.setdefault("synth_batches", [])
    previous = [r for r in entries if r["batch"] == record["batch"]]
    if previous:
        assert len(previous) == 1 and previous[0]["input_sha256"] == record["input_sha256"]
        assert previous[0]["files_sha256"] == record["files_sha256"]
        record = previous[0]
    else:
        entries.append(record)
        atomic_json(bus / "datasets.json", data)
atomic_json(directory / "private-upload.json", record)
print(json.dumps({"batch": record["batch"], "rows": record["rows"], "status": "AS1_PASS", "private_group_verified": True, "gpu_jobs_launched": 0}))
