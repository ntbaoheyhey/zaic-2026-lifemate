"""Review the completed cap1 public measurement without inference."""
import base64
import copy
import hashlib
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parents[2]
MAIN = Path("/Users/bao/Documents/ChatGPT/zaic")
KIT = Path("/Users/bao/Downloads/train+public_test")
H = MAIN / "outputs/handoff/v22"
SNAP = BASE / "work/c-analysis/v26D-79f4ce96"
sys.path[:0] = [str(SNAP / "scripts"), str(SNAP / "src"), str(BASE / "scripts")]
import v26_counters as c
from v22_assets import expand_assets
from v26_results import checked_collection, bind_public_measurement, delivery_gates


def load(p):
    return json.loads(p.read_text())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def relative(p):
    return str(p.relative_to(MAIN))


def save_new(p, value):
    with p.open("x") as f:
        json.dump(value, f, indent=2)
        f.write("\n")


req = load(H / "D2C.json")["v26_all_cap1_public_counter_intake"]
assert req["time"] == "2026-11-15T05:55:48.425636+07:00"
job, commit = req["job"], req["controller_commit"]
assert commit == "453ae9f1f3cafd4485cefbbfa2f75db458786f77"
assert sha(MAIN / req["result"]) == req["result_sha256"]
assert sha(MAIN / req["file"]) == req["sha256"]
stage = MAIN / "work/v26d/public" / job
declared = load(MAIN / req["result"])
for field, pin in [("counters_report", "counters_sha256"), ("delivery_report", "delivery_report_sha256")]:
    assert sha(MAIN / declared[field]) == declared[pin]
diffs = load(H / "C2A.json")["public_diffs"]
entry = next(x for x in diffs if x["file"] == req["file"])
baseline_name = "outputs/public/v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl"
baseline_entry = next(x for x in diffs if x["file"] == baseline_name)
counter_path = MAIN / entry["v26_counters"]["report"]
base_path = MAIN / baseline_entry["v26_counters"]["report"]
own, own_base = load(counter_path), load(base_path)
assert sha(counter_path) == entry["v26_counters"]["report_sha256"]
assert sha(base_path) == baseline_entry["v26_counters"]["report_sha256"]
reported, reported_base = load(stage / "counters.json"), load(stage / "baseline-counters.json")
assert own["counters"] == reported["counters"] == declared["value"]
assert {k: v for k, v in own_base["counters"].items() if k != "identity"} == {
    k: v for k, v in reported_base["counters"].items() if k != "identity"
}
assert reported_base["reference_traces"] == []
for group in ["overall", "new_apps", "seen_apps"]:
    own_identity = own_base["counters"]["identity"][group]
    declared_identity = reported_base["counters"]["identity"][group]
    assert own_identity["samples"] == own_identity["identical"] == declared_identity["samples"]
    assert own_identity["pct"] == 100.0
    assert declared_identity["identical"] is None and declared_identity["pct"] is None
assert own["sha256"] == req["sha256"] == reported["sha256"]
assert own["hardware"] == own_base["hardware"] == "t4"
for field in ["script_sha256", "catalog_sha256", "seen_catalog_sha256", "public_input_sha256"]:
    assert own[field] == reported[field] == own_base[field] == reported_base[field]
for report in [own, own_base]:
    assert sha(MAIN / report["file"]) == report["sha256"]
    for trace in report["traces"]:
        assert sha(MAIN / trace["path"]) == trace["sha256"]

jobs = [job, req["candidate_job"], req["control_job"]]
checks, specs, plans = {}, {}, {}
for current in jobs:
    directory, pre, collection = checked_collection(MAIN, current)
    plan = load(directory / "launch/plan.local.json")
    expanded = expand_assets(plan, directory / "shared-assets")
    for name, pin in pre["source_overlay_sha256"].items():
        approved = subprocess.check_output(["git", "show", commit + ":" + name], cwd=MAIN)
        assert hashlib.sha256(approved).hexdigest() == pin
        assert base64.b64decode(expanded["files"][name], validate=True) == approved
    checks[current] = {
        "plan_sha256": sha(directory / "launch/plan.local.json"),
        "collection_sha256": sha(directory / "collected/collection.json"),
        "preflight_sha256": sha(directory / "launch/cpu-preflight.json"),
        "collected_files_verified": len(collection["files_sha256"]),
        "expanded_input_files_verified": len(expanded["files"]),
        "source_overlay_sha256": pre["source_overlay_sha256"],
        "source_bytes_match_reviewed_commit": True,
        "worker_provenance_verified": True,
    }
    specs[current], plans[current] = pre["checkpoint_spec"], expanded
    if current == job:
        public_pre = pre
        shard_checks = []
        for index, shard in enumerate([plan, plan["paired_shard"]]):
            expanded_shard = expand_assets(shard, directory / "shared-assets")
            raw = base64.b64decode(expanded_shard["files"]["spec.json"], validate=True)
            assert json.loads(raw) == specs[job]
            assert hashlib.sha256(raw).hexdigest() == expanded_shard["pins"]["spec.json"]
            for name, pin in pre["source_overlay_sha256"].items():
                assert expanded_shard["pins"][name] == pin
                assert expanded_shard["files"][name] == expanded["files"][name]
            run = load(directory / f"collected/p{index}/public.run.json")
            assert run["status"] == "complete" and run["samples"] == 317
            assert run["index"] == index and run["count"] == 2
            assert run["watchdog_seconds"] == run["controller_seconds"] == 50
            assert run["batch_all_sample_clips"] is True
            shard_checks.append({"index": index, "expanded_files_verified": len(expanded_shard["files"]), "spec_sha256": expanded_shard["pins"]["spec.json"]})
        checks[current]["both_shards"] = shard_checks

previous_path = H / "C/v26d-f4-a152-all-cap1-01-independent-review.json"
assert sha(previous_path) == "81478c3bb8e82771eb8c372504cb17ecf11247961ca471a4ac4cacdcddec958d"
previous = load(previous_path)
candidate, control = [load(MAIN / f"outputs/kaggle/{j}/A152.score.json") for j in jobs[1:]]
for current, score in zip(jobs[1:], [candidate, control]):
    old = previous["measurement_checks"][current]
    assert sha(MAIN / f"outputs/kaggle/{current}/A152.score.json") == old["score_sha256"]
    assert old["collection_sha256"] == checks[current]["collection_sha256"] == score["collection_sha256"]
    assert old["plan_sha256"] == checks[current]["plan_sha256"]
    assert old["source_overlay_sha256"] == checks[current]["source_overlay_sha256"]
    assert score["spec"] == specs[current]
bind_public_measurement(public_pre, candidate, control, checks[job]["source_overlay_sha256"])
assert previous["public_preflight_binding"]["plan_sha256"] == checks[job]["plan_sha256"]
assert specs[job]["controller"]["max_recovery_calls"] == 1
assert all(specs[job]["controller"][f] is True for f in ["recover_empty_search", "date_table", "untranslated_fallback"])
review_path = H / "C/v26D-D1-independent-review.json"
assert sha(review_path) == "9782d492b734515aaec688dfde388ffca230c6f2c429bd209956b2f972365570"
review = load(review_path)
gates = delivery_gates(own["counters"], own_base["counters"], candidate, control, review, commit)
retained = load(stage / "delivery-gates.json")
assert all(retained[k] == v for k, v in gates.items())
binding = retained["measurement_binding"]
assert [binding[k] for k in ["public_job", "candidate_job", "control_job"]] == jobs
assert binding["public_plan_sha256"] == checks[job]["plan_sha256"]
for key, current in [("candidate_collection_sha256", jobs[1]), ("control_collection_sha256", jobs[2])]:
    assert binding[key] == checks[current]["collection_sha256"]
assert binding["controller_commit"] == commit
assert binding["source_overlay_sha256"] == checks[job]["source_overlay_sha256"]

hardware_bus = load(H / "D2C.json")["v26_public_hardware_receipts"]
hardware_item = next(x for x in hardware_bus["jobs"] if x["job"] == job)
hardware_path = MAIN / hardware_item["receipt"]
assert sha(hardware_path) == hardware_item["receipt_sha256"]
raw = load(hardware_path)
meta = raw["metadata"]
launch = hardware_path.parent
kernel = load(launch / "kernel/kernel-metadata.json")
pushed = load(launch / "push-result.json")
collection = load(launch.parent / "collected/collection.json")
assert raw["job"] == collection["job"] == job
assert raw["kernel_ref"] == meta["ref"] == kernel["id"] == collection["kernel_slug"]
assert pushed["ref"] == "/code/" + meta["ref"]
assert str(meta["id"]) == str(pushed["kernelId"])
assert meta["currentVersionNumber"] == raw["notebook_version"] == pushed["versionNumber"] == collection["notebook_version"] == 1
assert meta["machineShape"] == "NvidiaTeslaT4" and meta["isPrivate"] and meta["enableGpu"]
for remote_key, local_key in [("datasetDataSources", "dataset_sources"), ("kernelDataSources", "kernel_sources"), ("competitionDataSources", "competition_sources"), ("modelDataSources", "model_sources")]:
    assert set(meta[remote_key]) == set(kernel.get(local_key, []))
hardware = {"status": "VERIFIED_T4_EXACT_COMPLETED_JOB_VERSION_AND_ATTACHMENTS", "receipt": hardware_item["receipt"], "receipt_sha256": sha(hardware_path), "collection_sha256": checks[job]["collection_sha256"], "notebook_version": 1}

public_rows = c.read_rows([stage / "public.jsonl"])
sample_rows = c.read_rows([KIT / "public_test/public_test.jsonl"])
collected_rows = c.read_rows([MAIN / f"outputs/kaggle/{job}/collected/p{i}/public.jsonl" for i in [0, 1]])
assert list(public_rows) == list(sample_rows) == list(collected_rows)
assert all(public_rows[k]["tool_calls"] == collected_rows[k]["tool_calls"] for k in public_rows)
validation = subprocess.run([sys.executable, "-m", "zaic_tools", "--split", "public_test", "--root", str(KIT), "--validate", str(stage / "public.jsonl")], cwd=KIT / "public_test", capture_output=True, text=True)
assert validation.returncode == 0, "Official kit validator failed; inspect quarantined output."
validator_log = H / f"C/analysis-public/{job}-kit.log"
with validator_log.open("x") as f:
    f.write(validation.stdout + validation.stderr)
catalog = load(KIT / "public_test/public_test_tools_catalog.json")
tools, keywords = c.catalog_tools(catalog), c.app_keywords(catalog)
per_arm, aggregate, transcripts = {}, {}, {}
for label, report in [("candidate", own), ("baseline", own_base)]:
    predictions = c.read_rows([MAIN / report["file"]])
    traces = c.read_rows([MAIN / t["path"] for t in report["traces"]])
    totals, rows, histogram = Counter(), [], Counter()
    for ordinal, (sid, pred) in enumerate(predictions.items(), 1):
        trace = traces[sid]
        text, missing = c.request_history_text(sample_rows[sid], trace)
        assert not missing
        prior_empty, counts = False, Counter()
        for event in c.executed(trace):
            spec = tools[event["executed"]["name"]]
            if spec["kind"] == "write":
                unmentioned = not any(c.contains(text, phrase) for phrase in keywords[spec["app"]])
                category = ("both" if prior_empty else "unmentioned_only") if unmentioned else ("after_empty_only" if prior_empty else "neither")
                counts[category] += 1
                counts["proxy"] += unmentioned or prior_empty
                counts["writes"] += 1
            prior_empty |= c.empty_read(event, tools)
        fired, nonempty, unknown = c.recovery_counts(trace)
        assert unknown == 0
        assert fired <= (1 if label == "candidate" else 0)
        histogram[str(fired)] += 1
        slow = trace["elapsed_seconds"] > 27.5
        totals.update(counts)
        totals["slow_with_recovery"] += slow and fired > 0
        totals["slow_without_recovery"] += slow and fired == 0
        rows.append({"row": ordinal, "counts": dict(counts), "recovery_calls": fired, "recovery_nonempty": nonempty, "slow": slow})
    assert totals["proxy"] == report["counters"]["spurious_write_proxy"]
    assert totals["writes"] == report["counters"]["write_calls"]
    assert totals["unmentioned_only"] + totals["both"] == report["counters"]["write_app_unmentioned"]
    assert totals["after_empty_only"] + totals["both"] == report["counters"]["write_after_empty_read"]
    per_arm[label] = {"rows": rows, "recovery_count_histogram": dict(histogram)}
    aggregate[label] = dict(totals)
    transcripts[label] = {sid: {seg["audio"]: seg["text"] for seg in t["asr_segments"]} for sid, t in traces.items()}
assert transcripts["candidate"] == transcripts["baseline"]
row_evidence = H / f"C/analysis-public/{job}-proxy-rows.json"
save_new(row_evidence, {"scope": "Label-free counts and row ordinals only; no public wording or correctness labels.", **per_arm})
delta = {k: aggregate["candidate"].get(k, 0) - aggregate["baseline"].get(k, 0) for k in sorted(set(aggregate["candidate"]) | set(aggregate["baseline"]))}
assert delta["proxy"] == 21
assert gates["A152_delta"] == -1.0034556087187667 and gates["T4_over27_5_delta"] == 25
assert own["counters"]["samples_over_27_5s_on_t4"] == 63
assert own["counters"]["timeouts_at_50s"] == 0
assert gates["pass"] is False
assert not (MAIN / f"outputs/public/{job}-public.jsonl").exists()
report = {
    "time": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(), "request_time": req["time"],
    "status": "GO_MEASUREMENT_BINDING_DELIVERY_NO_GO", "binding_status": "GO", "delivery_status": "NO-GO",
    "delivery_requested": False, "controller_commit": commit,
    "public_file": own["file"], "public_sha256": own["sha256"],
    "counter_report": relative(counter_path), "counter_report_sha256": sha(counter_path),
    "baseline_report": relative(base_path), "baseline_report_sha256": sha(base_path),
    "all_candidate_counter_fields_match_D": True,
    "baseline_counter_match": "All metrics match except identity: C measures the baseline against itself (100%); D omits the baseline reference and records identity as unmeasured. This affects no gate or candidate identity.",
    "counters": own["counters"], "baseline_counters": own_base["counters"],
    "exact_measurement_checks": checks, "delivery_gates": gates,
    "A152_independent_review_reused": {"report": relative(previous_path), "sha256": sha(previous_path), "original_reexecuted_samples": 304, "exact_plan_collection_score_source_pins_reverified": True, "fresh_reexecution_this_review": False},
    "exact_source_rule_review": {"report": relative(review_path), "sha256": sha(review_path), "newer_controller_review_does_not_replace_this_measurement_source": True},
    "hardware": hardware, "kit_validator": {"exit_code": 0, "samples": 634, "log": relative(validator_log), "log_sha256": sha(validator_log)},
    "spurious_proxy_inspection": {"counts": aggregate, "candidate_minus_baseline": delta, "ASR_identical_samples": 634, "row_evidence": relative(row_evidence), "row_evidence_sha256": sha(row_evidence), "flag_to": ["A", "D"], "is_delivery_gate": False, "interpretation": "Lexical warning only, not incorrect-action labels, causal effects or a public score."},
    "cap1_recovery_count_histogram": per_arm["candidate"]["recovery_count_histogram"],
    "scope": "Exact original-controller cap1 measurement audit. Both unchanged delivery gates fail. No deliverable, repeated identical rerun, source33feae61 measurement, final flags, slot change, GPU, Docker or public-score approval.",
    "recovery_only_GO_unchanged": True, "no_model_or_GPU_or_network": True, "no_other_lane_changes": True,
    "auditor_script_sha256": sha(Path(__file__)),
}
out = H / f"C/{job}-independent-review.json"
save_new(out, report)
print(json.dumps({"report": relative(out), "sha256": sha(out), "time": report["time"], "status": report["status"], "delivery_gates": gates, "hardware_status": hardware["status"], "recovery_histogram": report["cap1_recovery_count_histogram"]}), flush=True)
