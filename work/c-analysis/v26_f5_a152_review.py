"""Independently bind and rescore D's two original-controller F5 A152 arms."""
import base64
import copy
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parents[2]
MAIN = Path("/Users/bao/Documents/ChatGPT/zaic")
KIT = Path("/Users/bao/Downloads/train+public_test")
H = MAIN / "outputs/handoff/v22"
SNAP = BASE / "work/c-analysis/v26D-79f4ce96"
sys.path[:0] = [str(SNAP / "scripts"), str(SNAP / "src"), str(BASE / "scripts")]
from v20_score_g0 import collect_panel, rollout_metric
from v22_assets import expand_assets
from v22_measurement import at_budget
from v26_results import checked_collection, bind_public_measurement
from v26_counters import recovery_counts
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


request = load(H / "D2C.json")["v26_F5_candidate_A152_intake"]
assert request["time"] == "2026-11-15T05:50:09.825821+07:00"
assert sha(MAIN / request["report"]) == request["report_sha256"]
gates = load(MAIN / request["report"])
notices = load(H / "D2C.json")["v26_F5_candidate_A152_gates"]["results"]
jobs = ["v26d-f5-a152-recovery-01", "v26d-f5-a152-all-cap1-01", "v26d-f5-a152-off-01"]
commit = "453ae9f1f3cafd4485cefbbfa2f75db458786f77"
checks, scores, plans = {}, {}, {}
for job in jobs:
    directory, pre, collection = checked_collection(MAIN, job)
    assert pre["panel"] == "A152"
    plan = expand_assets(load(directory / "launch/plan.local.json"), directory / "shared-assets")
    for name, pin in pre["source_overlay_sha256"].items():
        raw = subprocess.check_output(["git", "show", commit + ":" + name], cwd=MAIN)
        assert hashlib.sha256(raw).hexdigest() == pin
        assert base64.b64decode(plan["files"][name], validate=True) == raw
    score = load(directory / "A152.score.json")
    assert score["collection_sha256"] == sha(directory / "collected/collection.json")
    assert score["spec"] == pre["checkpoint_spec"]
    assert score["source_overlay_sha256"] == pre["source_overlay_sha256"]
    checks[job] = {
        "plan_sha256": pre["plan_sha256"],
        "collection_sha256": score["collection_sha256"],
        "score_sha256": sha(directory / "A152.score.json"),
        "collected_files_verified": len(collection["files_sha256"]),
        "expanded_files_verified": len(plan["files"]),
        "source_overlay_sha256": pre["source_overlay_sha256"],
        "worker_provenance_matches": True,
        "reviewed_source_bytes_match": True,
    }
    plans[job], scores[job] = plan, score
flags = ["recover_empty_search", "date_table", "untranslated_fallback"]
expected = [(True, False, False, 3), (True, True, True, 1), (False, False, False, 3)]
normalized = []
for job, expected_flags in zip(jobs, expected):
    spec = copy.deepcopy(scores[job]["spec"])
    got = tuple(spec["controller"].get(k, False) for k in flags) + (spec["controller"].get("max_recovery_calls", 3),)
    assert got == expected_flags, (job, got)
    for field in flags + ["max_recovery_calls"]:
        spec["controller"].pop(field, None)
    normalized.append(spec)
assert normalized[0] == normalized[1] == normalized[2]
assert len({json.dumps(checks[j]["source_overlay_sha256"], sort_keys=True) for j in jobs}) == 1

public_job = "v26d-f5-public-recovery-01"
public_directory = MAIN / "outputs/kaggle" / public_job
public_pre = load(public_directory / "launch/cpu-preflight.json")
public_plan = load(public_directory / "launch/plan.local.json")
assert sha(public_directory / "launch/plan.local.json") == public_pre["plan_sha256"]
assert public_pre["panel"] == "public"
bind_public_measurement(public_pre, scores[jobs[0]], scores[jobs[2]], checks[jobs[0]]["source_overlay_sha256"])
public_checks = []
for shard in [public_plan, public_plan["paired_shard"]]:
    expanded = expand_assets(shard, public_directory / "shared-assets")
    raw = base64.b64decode(expanded["files"]["spec.json"], validate=True)
    assert json.loads(raw) == scores[jobs[0]]["spec"]
    assert hashlib.sha256(raw).hexdigest() == expanded["pins"]["spec.json"]
    for name, pin in checks[jobs[0]]["source_overlay_sha256"].items():
        assert expanded["pins"][name] == pin
        assert expanded["files"][name] == plans[jobs[0]]["files"][name]
    public_checks.append({"index": shard["index"], "expanded_files_verified": len(expanded["files"]), "spec_sha256": expanded["pins"]["spec.json"]})

train = {row["id"]: row for row in read_jsonl(KIT / "train/train.jsonl")}
runtime, catalog = load_runtime(KIT, "train"), tools_from_catalog(KIT, "train")
rescored, manifests, panels, recovery = {}, {}, {}, {}
for job in jobs:
    raw = base64.b64decode(plans[job]["files"]["g1-evaluation/manifest.json"], validate=True)
    assert hashlib.sha256(raw).hexdigest() == scores[job]["spec"]["evaluation_manifest_sha256"]
    ids = json.loads(raw)["panels"]["A152"]
    assert len(ids) == len(set(ids)) == 152
    manifests[job] = ids
    directory = MAIN / "outputs/kaggle" / job
    paths = [directory / f"collected/p{i}/A152.jsonl" for i in [0, 1]]
    for i, path in enumerate(paths):
        assert [r["id"] for r in read_jsonl(path)] == ids[76*i:76*(i+1)]
        run = load(path.with_suffix(".run.json"))
        assert run["status"] == "complete" and run["watchdog_seconds"] == 50
    panel = collect_panel(paths, ids)
    assert panel["complete"]
    result = rollout_metric(panel, ids, KIT, train, catalog, runtime)
    assert result["details"] == scores[job]["details"]["details"]
    assert at_budget(result, 50) == scores[job]["at_50"]
    assert at_budget(result, 30) == scores[job]["at_30"]
    rescored[job] = {"actual_calls_reexecuted_samples": 152, "all_per_sample_train_scores_match": True, "at_50": at_budget(result, 50), "at_30": at_budget(result, 30)}
    panels[job] = panel
    histogram = {}
    for trace in panel["traces"].values():
        if "asr_segments" not in trace:
            assert trace.get("watchdog_fired") and trace.get("timed_out")
            histogram["unobserved_watchdog_trace"] = histogram.get("unobserved_watchdog_trace", 0) + 1
            continue
        fired, _, unknown = recovery_counts(trace)
        actual = [e for e in trace["trace"] if "controller_recovery" in e and isinstance(e.get("executed"), dict)]
        assert fired == len(actual) and unknown == 0
        cap = expected[jobs.index(job)][3] if job != jobs[2] else 0
        assert fired <= cap
        histogram[str(fired)] = histogram.get(str(fired), 0) + 1
    recovery[job] = histogram
    print(json.dumps({"job": job, "reexecuted_samples": 152, "at_50": rescored[job]["at_50"]}), flush=True)
assert all(ids == manifests[jobs[0]] for ids in manifests.values())
results = []
for job in jobs[:2]:
    notice = next(n for n in notices if n["job"] == job)
    score = rescored[job]["at_50"]
    control = rescored[jobs[2]]["at_50"]
    delta = score["value"] - control["value"]
    assert delta == notice["delta"] and score["value"] == notice["value"]
    assert score["timeouts"] == notice["timeouts"]
    assert (delta >= -1.0) == notice["A152_gate_pass"] is True
    assert sha(MAIN / notice["report"]) == notice["report_sha256"]
    asr = lambda t: {s["audio"]: s["text"] for s in t["asr_segments"]}
    comparable = [sid for sid in manifests[job] if "asr_segments" in panels[job]["traces"][sid] and "asr_segments" in panels[jobs[2]]["traces"][sid]]
    identical_asr = sum(asr(panels[job]["traces"][sid]) == asr(panels[jobs[2]]["traces"][sid]) for sid in comparable)
    assert identical_asr == len(comparable)
    assert 152 - len(comparable) == score["timeouts"]
    results.append({"job": job, "binding_status": "GO", "A152_score_gate_status": "PASS", "at_50": score, "control_at_50": control, "unrounded_delta": delta, "minimum_delta": -1.0, "ASR_comparable_samples": len(comparable), "ASR_identical_to_off": identical_asr, "ASR_unobserved_watchdog_samples": 152-len(comparable), "recovery_count_histogram": recovery[job]})
report = {
    "time": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(),
    "request_time": request["time"],
    "status": "GO_BINDING_A152_SCORE_GATES_PASS",
    "controller_commit": commit,
    "refinement_commit_used": False,
    "control_job": jobs[2],
    "measurement_checks": checks,
    "independent_A152_reexecution": rescored,
    "actual_calls_reexecuted_samples": 456,
    "results": results,
    "declared_gate_report_sha256": request["report_sha256"],
    "public_preflight_binding": {"job": public_job, "plan_sha256": public_pre["plan_sha256"], "both_shards": public_checks, "status": "SEALED_PLAN_MATCHES; COMPLETED_PUBLIC_MEASUREMENT_NOT_REVIEWED"},
    "scope": "Exact F5 completed A152 source/config binding and alarm gates only. All-cap1 has one recorded timeout@50; no extra gate or public approval is inferred. Separate source33feae61 review, F4 verdicts and slot assignments remain unchanged.",
    "no_model_or_GPU_or_network": True,
    "no_other_lane_changes": True,
    "auditor_script_sha256": sha(Path(__file__)),
}
out = H / "C/v26D-F5-candidate-A152-independent-review.json"
with out.open("x") as stream:
    json.dump(report, stream, indent=2)
    stream.write("\n")
print(json.dumps({"report": str(out.relative_to(MAIN)), "sha256": sha(out), "time": report["time"], "status": report["status"], "results": results}), flush=True)
