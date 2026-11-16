"""Locally verify the completed I11 receipt and its fixed six-pair gate."""
import base64
import hashlib
import json
import sys
from pathlib import Path

sys.path[:0] = ["scripts", "src"]
from v208_liger_probe import select_rows, verdict
from v208_merge_worker import LIGER_SHA256, probe_spec

job = "v20-i11-liger-b-01"
directory = Path("outputs/kaggle") / job / "collected"
output = Path("outputs/handoff/v20/i11-liger-b-01-verdict")
assert not output.exists(), "Preserve previous verdicts"
plan_path = Path("kaggle/jobs") / job / "plan.local.json"
plan = json.loads(plan_path.read_text())
assert probe_spec(plan) == (2700, "v208_liger_probe.py")
receipt = json.loads((directory / "input-provenance.json").read_text())
sha = lambda data: hashlib.sha256(data).hexdigest()
assert receipt["plan_sha256"] == sha(plan_path.read_bytes())
assert receipt["job"] == job and receipt["model"] == plan["model"]
assert receipt["file_pins"] == plan["pins"]
assert receipt["adapter_sha256"] == plan["adapter_sha256"]
assert receipt["base_pins"] == plan["base_pins"]
assert receipt["liger_wheel_sha256"] == LIGER_SHA256
assert receipt["single_gpu_per_process"] and receipt["backward_only"]
assert receipt["optimizer_updates"] == 0 and not receipt["training"]
assert not receipt["evaluation_labels_uploaded"] and not receipt["final_states_uploaded"]
for name, content in plan["files"].items():
    assert sha(base64.b64decode(content)) == plan["pins"][name]
config = json.loads(base64.b64decode(plan["files"]["bundle/config.json"]))
rows = [json.loads(line) for line in Path("outputs/handoff/v20/g0-data-03/G0-B.jsonl").read_text().splitlines()]
assert sorted(r["id"] for r in rows) == sorted(config["source_ids"])
assert not set(config["source_ids"]) & set(config["excluded_ancestry"])
selected = select_rows(rows)
report_path = directory / "probe/report.json"
pairs_path = directory / "probe/pairs.jsonl"
remote = json.loads(report_path.read_text())
pairs = [json.loads(line) for line in pairs_path.read_text().splitlines()]
assert remote["pairs"] == pairs
assert [(r["id"], r["tokens"]) for r in pairs] == [(r["id"], len(r["input_ids"])) for r in selected]
result = verdict(pairs)
for key, value in result.items():
    assert remote[key] == value, "Remote/local gate disagreement"
assert remote["parameter_objects_preserved"]
assert remote["runtime"]["liger-kernel"] == "0.8.5"
collection = json.loads((directory / "collection.json").read_text())
wall = json.loads((directory / "wall-result.json").read_text())
assert collection["cap_pass"] and wall["exit_code"] == 0
result.update(job=job, provenance_verified=True, gpu_hours_actual=collection["gpu_hours_actual"],
              runtime=remote["runtime"], gradients_checked=remote["gradients_checked"],
              source_hashes={str(p): sha(p.read_bytes()) for p in [plan_path, report_path, pairs_path]})
output.mkdir(parents=True)
(output / "report.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps({key: value for key, value in result.items() if key not in ("pairs", "source_hashes")}))
