"""Publish aggregate S1 prereview while preserving every existing lane field."""

import argparse
import fcntl
import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_text(path, value):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, prefix=path.name + ".", delete=False) as stream:
        stream.write(value)
        stream.flush()
        os.fsync(stream.fileno())
        temporary = stream.name
    os.replace(temporary, path)


def patch(path, values):
    with path.with_name(path.name + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = load(path)
        data.update(values)
        atomic_text(path, json.dumps(data, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    args = parser.parse_args()
    root = args.repo.resolve()
    handoff = root / "outputs/handoff/v22"
    release = root / "outputs/release/v24-solution1-c21-013"
    now = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat()
    proof = handoff / "C/analysis-public/v26B-corrected-s1-parity-independent-20261115.json"
    assert sha(proof) == "6d79626141ab33aa5573e0620438b99a8eed9e1325b5858b6eaf2b0dbf4b6ffc"
    audit = load(proof)
    qualified = load(release / "qualification-context/release.json")
    input_sha = sha(args.data_root / "public_test/public_test.jsonl")
    binding = []
    for job in ("v24b-s1-c21-013-paired-p0-01", "v24b-s1-c21-013-paired-p1-03", "v24b-s1-c21-013-notebook-p0-01"):
        directory = root / "outputs/kaggle" / job / "collected"
        collection = load(directory / "collection.json")
        runtime = load(directory / "runtime.json")
        assert sha(directory / "runtime.json") == collection["files_sha256"]["runtime.json"]
        assert runtime["gpu"] == "Tesla T4"
        phases = []
        for mode, phase in collection["phases"].items():
            path = root / phase["phase_root"]
            receipt = load(path / "input-receipt.json")
            run = load((root / phase["prediction"]).with_suffix(".run.json"))
            assert receipt["input_sha256"] == run["input_sha256"] == input_sha
            assert receipt["samples"] == 634 and receipt["panel"] == qualified["qualification_panel"]
            phases.append({"mode": mode, "shard": phase["shard"], "input_receipt_sha256": sha(path / "input-receipt.json"), "input_and_panel_match": True})
        binding.append({"job": job, "runtime_sha256": sha(directory / "runtime.json"), "gpu": runtime["gpu"], "phases": phases})
    lane_b = load(handoff / "B2C.json")
    assert not any(lane_b.get(k) for k in ("s1_ready", "s2_pre_ready", "final_ready"))
    smoke = lane_b["s1_cpu_smoke_resource_blocker"]
    prior = smoke["terminal_result"]
    preserved = root / prior["receipt"]
    assert sha(preserved) == prior["receipt_sha256"] == "5c5af1b97125fd8a2e31fc7754d09ca8a035e37e8e0957b465c81f3e4f7d106d"
    preserved_obj = load(preserved)
    for name, expected in preserved_obj["files_sha256"].items():
        assert sha(preserved.parent / name) == expected, name
    assert prior["successful_samples"] == 2 and prior["execution_errors"] == 1
    assert prior["container_OOMKilled"] and preserved_obj["original_VM_restored"]
    watch = load(release / "finish-watch.json")
    assert watch["status"] == "RUNNING_SMOKE" and watch["cpu_smoke_attempt"] == 3
    os.kill(watch["pid"], 0)
    assert watch["release_sha256"] == audit["manifest_binding"]["sealed_sha256"]
    assert watch["parity_sha256"] == sha(release / "parity.json")
    image_validation = root / lane_b["s1_payload_repair"]["validation"]
    assert sha(image_validation) == lane_b["s1_payload_repair"]["validation_sha256"]
    assert load(image_validation)["image_id"] == watch["image_id"]
    old = load(handoff / "C/v26-heartbeat-latest.json")
    inputs = {name: sha(handoff / name) for name in ("A2C.json", "D2C.json", "B2C.json", "PUBLIC.md")}
    assert all(inputs[name] == old["inputs_sha256"][name] for name in ("A2C.json", "D2C.json", "PUBLIC.md"))
    for path in ("outputs/kaggle/v26d-f5-public-recovery-01/collected/collection.json", "work/v26d/public/v26d-f5-public-recovery-01/public.jsonl"):
        assert not (root / path).exists()
    report = {
        "time": now, "reviewer": "C", "status": "PASS_CORRECTED_QUALIFICATION_PREREVIEW", "source_commit": audit["source_commit"],
        "report": str(proof.relative_to(root)), "report_sha256": sha(proof),
        "p50": {"samples": 634, "identical_to_reference": 634},
        "p30": {"samples": 634, "identical_to_p50": 595, "strict_deadline_prefixes": 39, "unexpected": 0, "all39_prefix_states_independently_reexecuted": True, "max_elapsed_seconds": audit["actual_reexecution"]["p30"]["max_seconds"]},
        "notebook": {"samples": 317, "predictions_identical": 317, "unchanged_code_cells_executed": 4, "time_policy": audit["notebook_timing_policy"]},
        "real_ToolEnv_samples": sum(v["samples"] for v in audit["actual_reexecution"].values()),
        "actual_calls_reexecuted": sum(v["actual_calls_reexecuted"] for v in audit["actual_reexecution"].values()),
        "all_observations_and_final_state_hashes_match": True, "kit_validation": audit["kit_validation"],
        "input_sha256": input_sha, "runtime_input_binding": binding, "manifest_binding": audit["manifest_binding"],
        "image_payload_receipt": {"path": str(image_validation.relative_to(root)), "sha256": sha(image_validation), "scope": "B receipt rehashed; C has not independently inspected the final image or tar."},
        "smoke": {"B_notice_time": smoke["time"], "attempt2_status": "FAIL_OOM", "attempt2_successful_samples": 2, "attempt2_errors": 1, "attempt2_timeouts": 0, "attempt2_preservation_sha256": sha(preserved), "attempt2_preserved_files_rehashed": len(preserved_obj["files_sha256"]), "attempt2_VM_restore_receipt_verified": True, "attempt3_status": "RUNNING_SMOKE", "attempt3_driver_alive_observed_at": now, "attempt3_same_image_id": watch["image_id"], "attempt3_launch_sha256": sha(release / "cpu-smoke-memory-retry/attempt3-launch.json"), "attempt3_result_not_established": True},
        "scope": audit["scope"], "tar_go": False, "s1_ready": False, "rtx5090_timing_measured": False,
        "remaining": audit["remaining"], "C_verdict_due": "2026-11-15T09:00:00+07:00",
        "no_training_model_load_GPU_Docker_mutation_or_other_lane_interference": True,
    }
    out = handoff / "C/v26B-corrected-s1-prereview.json"
    with out.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    ack = {key: report[key] for key in ("time", "status", "source_commit", "p50", "p30", "notebook", "real_ToolEnv_samples", "actual_calls_reexecuted", "all_observations_and_final_state_hashes_match", "tar_go", "rtx5090_timing_measured", "remaining", "C_verdict_due")}
    ack.update(report=str(out.relative_to(root)), report_sha256=sha(out), manifest_binding=report["manifest_binding"], scope="Qualification evidence only. Preserved original P30 failure is not overwritten. Corrected P30 prefixes satisfy the separate acknowledged deadline contract. Final tar verdict still requires completed smoke, restoration, export/load and image checks.")
    patch(handoff / "C2B.json", {"v26_corrected_s1_qualification_prereview": ack, "updated_at": now})
    patch(handoff / "C2A.json", {"v26_S1_parity_prereview": ack, "updated_at": now})
    completed = old["completed_review_publications"] + [{"time": now, "status": "PREREVIEW_PUBLISHED_NO_TAR_VERDICT", "report": str(out.relative_to(root)), "report_sha256": sha(out), "responses": ["C2B.v26_corrected_s1_qualification_prereview", "C2A.v26_S1_parity_prereview"], "explicit_tar_request_received": False}]
    heartbeat = {"time": now, "status": "S1_CORRECTED_QUALIFICATION_VERIFIED_SMOKE3_RUNNING_TAR_PENDING", "inputs_sha256": inputs, "report": str(out.relative_to(root)), "report_sha256": sha(out), "pending_requests": [], "PUBLIC_changed": False, "counter_refresh_needed": False, "handoff_inputs_changed": True, "free_gib": shutil.disk_usage(root).free / 2**30, "active_current_chat_schedules": 1, "completed_review_publications": completed, "S1": {"status": "C_QUALIFICATION_PREREVIEW_PASS_B_SMOKE_ATTEMPT3_RUNNING_TAR_PENDING", "source_notice_time": smoke["time"], "source_commit": audit["source_commit"], "verified_samples": 634, "full634_qualified": True, "C_independent_qualification_pass": True, "tar_ready": False, "tar_go": False, "P30_strict_prefix_states_verified": 39, "notebook_predictions_identical": 317, "real_ToolEnv_samples": 1585, "smoke_attempt3_running": True, "report": str(out.relative_to(root)), "report_sha256": sha(out), "C_verdict_due": "2026-11-15T09:00:00+07:00"}}
    patch(handoff / "C/v26-heartbeat-latest.json", heartbeat)
    lines = [
        "v26-C active, replaces v24-C",
        f"Updated {now}; c-asr df148c81d286; A/D/PUBLIC unchanged; no unanswered v26 request.",
        "C0 DONE before05:00;26 public files measured;3 historical paths UNMEASURED;current PUBLIC covered.",
        "C1 exact G1a-G1e/G1f GO unchanged;provenance amendment retained;changed arms require fresh GO.",
        "C2 required-text33feae61 GO;receipt-selector e50bbf5d GO;old453ae9f1 evidence valid;freeze review Sun21:30.",
        "C3 all-cap1 delivery NO-GO:A152 delta-1.0034556087187667;T4 slow63 vs38;timeouts0;user informed.",
        "C3 recovery03 delivery GO;F5 A152 score gates PASS;all-cap1 has1 timeout;F5 public still pending.",
        "C3 counters/answers current;proxy A/D only;continuous until Mon14:00;no slot or flag change.",
        "C4 corrected S1 independent PASS:P50 634;P30 595+39 verified prefixes;notebook317;1585 ToolEnv replays.",
        "C4 seal SHA difference explained;1613 source files rehashed;B CPU3 attempt3 running after preserved OOM;no tar GO.",
        "C4 S1 Sun09:00;S2-pre Mon07:00;final Mon20:45;C2/C3/C4 DONE absent;no model/GPU/Docker action.",
        "Exactly one current-chat15-minute schedule verified;next:new public/request or completed S1 smoke/tar.",
    ]
    assert len(lines) <= 12
    path = handoff / "C-NOW.md"
    with path.with_name(path.name + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        atomic_text(path, "\n".join(lines) + "\n")
    for name, key in (("C2A.json", "v26_S1_parity_prereview"), ("C2B.json", "v26_corrected_s1_qualification_prereview")):
        assert load(handoff / name)[key]["report_sha256"] == sha(out)
    print(json.dumps({"time": now, "report": str(out.relative_to(root)), "sha256": sha(out), "ToolEnv_samples": report["real_ToolEnv_samples"], "actual_calls": report["actual_calls_reexecuted"], "manifest_sources": report["manifest_binding"]["sealed_source_files_rehashed"], "tar_go": False, "C_NOW_lines": len(lines), "preserved_OOM_files": len(preserved_obj["files_sha256"])}))


if __name__ == "__main__":
    main()
