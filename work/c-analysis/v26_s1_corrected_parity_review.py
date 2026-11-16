"""Independently audit retained S1 qualification without models or Docker actions."""

import argparse
import hashlib
import json
import math
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from lifemate.data import load_runtime


def read(path):
    return json.loads(path.read_text())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def ids_hash(panel):
    return hashlib.sha256("\n".join(r["id"] for r in panel).encode()).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def prediction(row):
    return {k: row[k] for k in ("id", "tool_calls", "state_hash")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repo, kit, out = args.repo.resolve(), args.data_root.resolve(), args.output.resolve()
    require(not out.exists(), "Never replace published evidence")
    require(out.is_relative_to(repo / "outputs/handoff/v22/C/analysis-public"), "Public quarantine required")
    release = repo / "outputs/release/v24-solution1-c21-013"
    declared = read(release / "parity.json")
    source = "2eba07d51ea6ad5e8528e99ea52b01b37bf7e0ba"
    require(declared["source_commit"] == source, "Source differs")
    pins = {}

    def pin(path, expected=None):
        value = sha(path)
        if expected is not None:
            require(value == expected, "Input pin mismatch: " + str(path.relative_to(repo)))
        pins[str(path.relative_to(repo))] = value
        return value

    pin(release / "parity.json", "a4c3900ec0f3754193e19d0fce540f77ffcf3d688366e0ce7ed36a8f169db0bb")
    qualified = read(release / "qualification-context/release.json")
    sealed = read(release / "context/release.json")
    qualified_sha = pin(release / "qualification-context/release.json", declared["qualified_release_sha256"])
    sealed_sha = pin(release / "context/release.json")
    require(qualified["source_commit"] == sealed["source_commit"] == source, "Manifest source differs")
    require(qualified["status"] == "qualification" and sealed["status"] == "sealed", "Unexpected seal states")
    changes = {k for k in qualified.keys() | sealed.keys() if qualified.get(k) != sealed.get(k)}
    require(changes == {"status", "source_sha256", "training_reproduction", "qualification"}, "Unexpected manifest changes")
    old, new = qualified["source_sha256"], sealed["source_sha256"]
    require(all(new.get(k) == v for k, v in old.items()), "Qualified source changed or removed")
    added = set(new) - set(old)
    require(all(k.startswith("training_code/") or k in {"qualification/release.json", "qualification/parity.json"} for k in added), "Unexpected added payload")
    require(qualified["models"] == sealed["models"], "Model pins changed")
    for name, expected in new.items():
        require(sha(release / "context" / name) == expected, "Sealed source bytes differ: " + name)
    require((release / "context/qualification/release.json").read_bytes() == (release / "qualification-context/release.json").read_bytes(), "Embedded qualified manifest differs")
    aggregate = read(release / "context/qualification/parity.json")
    require(aggregate["full_report_sha256"] == sha(release / "parity.json"), "Embedded parity binding differs")
    require(aggregate["p50_identical"] == 634 and aggregate["p30_deadline_prefixes"] == 39 and aggregate["notebook_predictions_identical"] == 317, "Embedded parity counts differ")

    input_rows = rows(kit / "public_test/public_test.jsonl")
    panel = qualified["qualification_panel"]
    require(len(input_rows) == len({r["id"] for r in input_rows}) == 634, "Incomplete input panel")
    require(ids_hash(input_rows) == panel["ids_sha256"], "Input IDs changed")
    raw = json.dumps(input_rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    require(hashlib.sha256(raw).hexdigest() == panel["rows_sha256"], "Input rows changed")
    jobs = ["v24b-s1-c21-013-paired-p0-01", "v24b-s1-c21-013-paired-p1-03", "v24b-s1-c21-013-notebook-p0-01"]
    phases, collections = {}, []
    for index, job in enumerate(jobs):
        directory = repo / "outputs/kaggle" / job / "collected"
        collection = read(directory / "collection.json")
        pin(directory / "collection.json")
        require(collection["status"] == "COMPLETE_COMPARISON_PENDING" and collection["source_commit"] == source, "Collection source/status differs")
        require(collection["shard"] == (index if index < 2 else 0), "Collection shard differs")
        for name, expected in collection["files_sha256"].items():
            pin(directory / name, expected)
        collections.append({"job": job, "pinned_files_verified": len(collection["files_sha256"])})
        for mode, phase in collection["phases"].items():
            path = repo / phase["prediction"]
            root = repo / phase["phase_root"]
            result = read(root / "qualification-result.json")
            require(result["release_sha256"] == qualified_sha == pin(root / "qualified-release.json"), "Qualification manifest differs")
            require(result["mode"] == mode and result["source_commit"] == source and result["shard"] == phase["shard"], "Phase result binding differs")
            run = read(path.with_suffix(".run.json"))
            data = rows(path)
            shard = phase["shard"]
            expected_ids = [r["id"] for r in input_rows[shard * 317:(shard + 1) * 317]]
            require([r["id"] for r in data] == expected_ids, "Phase sample selection differs")
            expected = {"release_sha256": qualified_sha, "split": "public_test", "cpu_smoke": False, "qualification_only": True, "qualification_shard": shard, "samples": 317, "selection_sha256": ids_hash(data), "watchdog_seconds": 30 if mode == "p30" else 50, "internal_seconds": 27 if mode == "p30" else 0, "output_time_unit": "milliseconds"}
            require(all(type(run.get(k)) is type(v) and run.get(k) == v for k, v in expected.items()), "Phase runtime binding differs")
            phases[(mode, shard)] = path
    evidence = release / "parity-evidence"
    paths = {mode: evidence / (mode + ".jsonl") for mode in ("p50", "p30")}
    paths["notebook"] = phases[("notebook", 0)]
    for mode in ("p50", "p30"):
        for suffix in (".jsonl", ".traces.jsonl"):
            joined = b"".join(phases[(mode, i)].with_suffix(suffix).read_bytes() for i in (0, 1))
            require(paths[mode].with_suffix(suffix).read_bytes() == joined, "Joined phase bytes differ")
    reference = repo / "outputs/public/v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl"
    pin(reference, declared["files_sha256"]["reference"])
    panels = {name: rows(path) for name, path in paths.items()}
    require([prediction(r) for r in rows(reference)] == [prediction(r) for r in panels["p50"]], "P50/reference content differs")
    require([prediction(r) for r in panels["notebook"]] == [prediction(r) for r in panels["p50"][:317]], "Notebook/P50 content differs")
    notebook_source = release / "context/predict_notebook.ipynb"
    executed = repo / "outputs/kaggle" / jobs[2] / "collected/executed-notebook.ipynb"
    pin(notebook_source, declared["files_sha256"]["notebook_source"])
    pin(executed, declared["files_sha256"]["executed_notebook"])
    original_cells, executed_cells = ([c for c in read(p)["cells"] if c["cell_type"] == "code"] for p in (notebook_source, executed))
    require(len(original_cells) == len(executed_cells) == 4, "Notebook cell count differs")
    require(["".join(c["source"]) for c in original_cells] == ["".join(c["source"]) for c in executed_cells], "Notebook source changed")
    require([c.get("execution_count") for c in executed_cells] == [1, 2, 3, 4], "Notebook execution incomplete")
    require(not any(o.get("output_type") == "error" for c in executed_cells for o in c.get("outputs", [])), "Notebook execution error")

    runtime = load_runtime(kit, "public_test")
    audits, prefix_rows, kit_checks = {}, [], {}
    for mode, path in paths.items():
        pin(path, declared["files_sha256"][mode])
        trace_path = path.with_suffix(".traces.jsonl")
        pin(trace_path, declared["files_sha256"].get(mode + "_traces"))
        traces = rows(trace_path)
        require([r["id"] for r in traces] == [r["id"] for r in panels[mode]], "Trace IDs differ")
        checked, calls_total, results_equal = [], 0, 0
        for index, (row, trace) in enumerate(zip(panels[mode], traces, strict=True)):
            require(set(row) == {"id", "tool_calls", "state_hash", "time"} and type(row["time"]) is int and row["time"] >= 0, "Output fields invalid")
            elapsed = trace.get("elapsed_seconds")
            watchdog = 30 if mode == "p30" else 50
            require(type(elapsed) in (int, float) and math.isfinite(elapsed) and 0 <= elapsed <= watchdog and int(elapsed * 1000) == row["time"], "Measured time binding failed")
            require(trace.get("watchdog_seconds") == watchdog and trace.get("execution_error") is False, "Watchdog or execution error")
            require(all(trace.get(k) is True for k in ("state_hash_known", "actual_calls_complete", "tool_completion_known")), "Incomplete execution receipt")
            events = [e for e in trace["trace"] if isinstance(e.get("executed"), dict)]
            require([e["executed"] for e in events] == row["tool_calls"], "Actual calls differ from prediction")
            env = runtime.ToolEnv("public_test", row["id"], root=kit)
            for call, event in zip(row["tool_calls"], events, strict=True):
                actual = env.call(call["name"], call["arguments"])
                require(actual == event["result"], "ToolEnv result differs: " + mode + " row " + str(index + 1))
                calls_total += 1
                results_equal += 1
            require(env.get_state_hash() == row["state_hash"], "Replayed state hash differs: " + mode + " row " + str(index + 1))
            checked.append({"row": index + 1, "calls": len(events), "final_state_hash_verified": True})
            if mode == "p30" and prediction(row) != prediction(panels["p50"][index]):
                full = panels["p50"][index]
                require(len(row["tool_calls"]) < len(full["tool_calls"]) and row["tool_calls"] == full["tool_calls"][:len(row["tool_calls"])], "P30 is not a strict executed-call prefix")
                require(full["time"] > 27000 and trace.get("stop_reason") == "soft_deadline" and trace.get("soft_deadline_reached") is True, "P30 prefix lacks measured deadline explanation")
                prefix_rows.append({"row": index + 1, "p30_calls": len(events), "p50_calls": len(full["tool_calls"]), "state_hash_verified": True})
        audits[mode] = {"samples": len(checked), "real_ToolEnv_instances": len(checked), "actual_calls_reexecuted": calls_total, "observations_identical": results_equal, "state_hash_matches": len(checked), "measured_time_matches": len(checked), "max_seconds": max(t["elapsed_seconds"] for t in traces), "rows": checked}
        log = out.with_name(out.stem + "-" + mode + "-kit.log")
        require(not log.exists(), "Never replace kit evidence")
        result = subprocess.run([sys.executable, "-m", "zaic_tools", "--split", "public_test", "--root", str(kit), "--validate", str(path)], cwd=kit / "public_test", capture_output=True, text=True, timeout=120, check=False)
        with log.open("x") as stream:
            stream.write(result.stdout + result.stderr)
        kit_checks[mode] = {"exit_code": result.returncode, "log": str(log.relative_to(repo)), "log_sha256": sha(log), "prediction_sha256": sha(path)}
        require(result.returncode == 0, "Kit validation failed")
        print(json.dumps({"phase": mode, **{k: v for k, v in audits[mode].items() if k != "rows"}}), flush=True)
    require(len(prefix_rows) == 39, "Prefix count differs")
    require([r["row"] - 1 for r in prefix_rows] == [r["index"] for r in declared["p30"]["deadline_prefixes"]], "Declared prefix locations differ")
    report = {
        "time": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(),
        "reviewer": "C", "status": "PASS_CORRECTED_QUALIFICATION_PREREVIEW", "source_commit": source,
        "script_sha256": sha(Path(__file__)), "pins": pins, "collections": collections,
        "manifest_binding": {"qualified_sha256": qualified_sha, "sealed_sha256": sealed_sha, "qualified_source_files_unchanged": len(old), "sealed_source_files_rehashed": len(new), "added_files_by_prefix": dict(Counter(k.split('/')[0] for k in added)), "model_pins_unchanged": True, "model_files": sum(len(m["files_sha256"]) for m in sealed["models"].values()), "model_weight_bytes_rehashed_in_this_audit": False, "explanation": "Seal changes status, adds training reproduction and aggregate qualification receipts; every qualified source pin, inference setting and model pin remains identical."},
        "P50_identical": 634, "P30_identical": 595, "P30_strict_deadline_prefixes": 39,
        "P30_unexplained": 0, "notebook_predictions_identical": 317, "notebook_cells_unchanged_executed": 4,
        "notebook_timing_policy": "Each execution retains milliseconds derived from its own trace; time equality is not required.",
        "actual_reexecution": audits, "prefix_rows": prefix_rows, "kit_validation": kit_checks,
        "tar_go": False, "rtx5090_timing_measured": False,
        "remaining": ["Successful exact-image network-none CPU3 smoke", "VM restoration receipt", "Tar integrity and exact loaded image ID", "Final image payload/configuration/parameter/offline inspection"],
        "scope": "Independent read-only retained-evidence review and real ToolEnv reexecution. No model inference, GPU, Docker action, score claim or public wording shared. Final tar verdict remains pending. The <=3 content-difference threshold applies to P50; measured P30 deadline prefixes retain the previously acknowledged separate contract.",
    }
    with out.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"report": str(out.relative_to(repo)), "sha256": sha(out), "status": report["status"]}), flush=True)


if __name__ == "__main__":
    main()
