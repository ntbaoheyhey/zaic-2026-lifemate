"""Read-only scoring audit of completed oracle chunks; no model execution."""
import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "src")
sys.path.insert(0, "scripts")
from diagnose_runs import paired_bootstrap
from lifemate.run_io import atomic_json

parser = argparse.ArgumentParser()
parser.add_argument("mode", choices=["names", "sequence"])
parser.add_argument("--version", default="03")
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
assert not args.output.exists(), "Never overwrite a prior result"
base = Path("outputs/v10-d")
stem = base / f"main-oracle-{args.mode}-{args.version}"
load = lambda p: json.loads(Path(p).read_text())
rows = lambda p: [json.loads(line) for line in Path(p).read_text().splitlines()]
control = load(base / "main-gold-diagnosis.json")
candidate = load(base / f"main-oracle-{args.mode}-diagnosis-{args.version}.json")
run = load(stem.with_suffix(".run.json"))
assert run["status"] == "complete" and run["samples"] == 152
assert len(run["parts"]) == 4
for part, digest in zip(run["parts"], run["part_hashes"], strict=True):
    assert hashlib.sha256(Path(part).read_bytes()).hexdigest() == digest
control_run = load(base / "main-gold152-01.run.json")
core_parity = all(hashlib.sha256(Path("src/lifemate", k).read_bytes()).hexdigest() == v
                  for k, v in control_run["source_sha256"].items())
assert core_parity
traces = {r["id"]: r for r in rows(stem.with_suffix(".traces.jsonl"))}
predictions = {r["id"]: r for r in rows(stem.with_suffix(".jsonl"))}
labels = {r["id"]: r for r in rows(candidate["labels"])}
assert len(predictions) == len(traces) == len(labels) == 152
names_exact = 0
outside = 0
parse_errors = 0
stops = Counter()
for id_, trace in traces.items():
    expected = [c["name"] for c in labels[id_]["gold_calls"]]
    actual = [c["name"] for c in predictions[id_]["tool_calls"]]
    assert expected == trace["oracle_name_sequence"]
    names_exact += actual == expected
    outside += sum(name not in expected for name in actual)
    parse_errors += sum("parse_error" in event for event in trace["oracle_interventions"])
    stops[trace["stop_reason"]] += 1
assert outside == 0
subgroups = {}
for label, is_empty in [("gold_empty", True), ("gold_action", False)]:
    ids = {id_ for id_, row in labels.items() if (not row["gold_calls"]) == is_empty}
    c = [d for d in control["metrics"]["details"] if d["id"] in ids]
    n = [d for d in candidate["metrics"]["details"] if d["id"] in ids]
    old = sum(d["score_with_recorded_timeouts"] for d in c)
    new = sum(d["score_with_recorded_timeouts"] for d in n)
    subgroups[label] = dict(samples=len(ids), control_score=100*old/len(ids),
                           candidate_score=100*new/len(ids), contribution_points=100*(new-old)/152)
summary = dict(mode=args.mode, control=control["predictions"], candidate=candidate["predictions"],
               control_score=control["metrics"]["score_with_recorded_timeouts"],
               candidate_score=candidate["metrics"]["score_with_recorded_timeouts"],
               pair=paired_bootstrap(control["metrics"], candidate["metrics"], repeats=10000),
               exact_name_sequence=names_exact, outside_oracle_name_calls=outside,
               oracle_parse_error_turns=parse_errors, stop_reasons=dict(stops), subgroups=subgroups,
               false_empty=candidate["groups"].get("false_empty", {}).get("samples", 0),
               timeouts=candidate["metrics"]["timeouts"],
               execution_errors=candidate["metrics"]["execution_errors"],
               schema_rejections=sum(d["schema_rejections"] for d in candidate["metrics"]["details"]),
               invalid_hashes=sum(not d["hash_valid"] for d in candidate["metrics"]["details"]),
               same19coreSHA=core_parity,
               caveat="Label-aware diagnostic only. Names includes perfect empty detection and reduced schema. Sequence also supplies count/stop; controller can block incomplete arguments. Independent of CPU argument/prefix probes; no additive waterfall or latency claim.")
atomic_json(args.output, summary)
print(json.dumps(summary, ensure_ascii=False))
