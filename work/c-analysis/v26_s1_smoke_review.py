"""Independently replay completed S1 CPU smoke and verify restored VM settings."""

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from v26_s1_publish_prereview import load, patch, sha

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from lifemate.data import load_runtime, read_jsonl


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    args = parser.parse_args()
    repo, kit = args.repo.resolve(), args.data_root.resolve()
    handoff = repo / "outputs/handoff/v22"
    root = repo / "outputs/release/v24-solution1-c21-013"
    notice = load(handoff / "B2C.json")["s1_cpu_smoke_resource_blocker"]["successful_result"]
    receipt = load(root / "cpu3-receipt.json")
    assert sha(root / "cpu3-receipt.json") == notice["receipt_sha256"]
    assert receipt["status"] == "PASS" and receipt["samples"] == 3
    assert receipt["image_id"] == notice["image_id"] == "sha256:1e27c92631eecb347e286231973064621c15fab9a630959b3516bc541ab2c95e"
    assert receipt["release_sha256"] == sha(root / "context/release.json") == "cccec67603e45e56661a3d8818f60d7d8204e1eef847c7691e5725cd65fe313b"
    assert receipt["network"] == "none" and receipt["cpu_watchdog"] == 7200
    assert sha(root / "cpu3.log") == receipt["log_sha256"]
    prediction_path = root / "cpu3/submission.jsonl"
    trace_path = root / "cpu3/submission.traces.jsonl"
    assert sha(prediction_path) == receipt["prediction_sha256"]
    assert sha(trace_path) == receipt["trace_sha256"]
    predictions, traces = read_jsonl(prediction_path), read_jsonl(trace_path)
    ids = [r["id"] for r in read_jsonl(kit / "public_test/public_test.jsonl")[:3]]
    assert [r["id"] for r in predictions] == [r["id"] for r in traces] == ids
    run = load(root / "cpu3/submission.run.json")
    assert run["cpu_smoke"] is True and run["cpu_watchdog"] == run["watchdog_seconds"] == 7200
    assert run["release_sha256"] == receipt["release_sha256"]
    assert run["input_sha256"] == sha(kit / "public_test/public_test.jsonl")
    runtime = load_runtime(kit, "public_test")
    details, outcome_pins = [], {}
    for index, (prediction, trace) in enumerate(zip(predictions, traces, strict=True)):
        assert set(prediction) == {"id", "tool_calls", "state_hash", "time"}
        assert type(prediction["time"]) is int and prediction["time"] == int(trace["elapsed_seconds"] * 1000)
        assert 0 <= trace["elapsed_seconds"] < 7200 and trace["watchdog_seconds"] == 7200
        assert trace["execution_error"] is False and trace["timed_out"] is False
        assert trace["actual_calls_complete"] is True and trace["state_hash_known"] is True
        assert trace["environment_owner"] == "parent"
        actual = {k: prediction[k] for k in ("id", "tool_calls", "state_hash")}
        for name in ("outcome.json", "environment.json"):
            path = root / "cpu3/submission.watchdog" / f"{index:06d}" / name
            record = load(path)
            assert record["prediction"] == actual
            if name == "environment.json":
                assert not record["pending"]
            outcome_pins[str(path.relative_to(repo))] = sha(path)
        events = [event for event in trace["trace"] if isinstance(event.get("executed"), dict)]
        assert [event["executed"] for event in events] == prediction["tool_calls"]
        env = runtime.ToolEnv("public_test", prediction["id"], root=kit)
        for call, event in zip(prediction["tool_calls"], events, strict=True):
            assert env.call(call["name"], call["arguments"]) == event["result"]
        assert env.get_state_hash() == prediction["state_hash"]
        details.append({"row": index + 1, "actual_calls_reexecuted": len(events), "observations_identical": True, "state_hash_identical": True, "measured_elapsed_seconds": trace["elapsed_seconds"]})
    assert [r["measured_elapsed_seconds"] for r in details] == receipt["elapsed_seconds"] == notice["elapsed_seconds"]
    vm_path = root / "cpu3-vm-memory-adjustment.json"
    vm = load(vm_path)
    assert sha(vm_path) == notice["vm_restoration_sha256"]
    assert vm["status"] == "RESTORED" and vm["last_action"] == "restore" and vm["restored_at"]
    settings = load(Path.home() / "Library/Group Containers/group.com.docker/settings-store.json")
    assert all(settings.get(key) == value for key, value in vm["old"].items())
    live_memory_mib = int(subprocess.check_output(["docker", "info", "--format", "{{json .MemTotal}}"], text=True)) / 2**20
    assert abs(live_memory_mib - vm["old"]["MemoryMiB"]) < 1024
    prior = load(handoff / "C/v26B-s1-static-prereview.json")
    assert prior["smoke_readonly_observation"]["image_id_matches"] and prior["smoke_readonly_observation"]["network"] == "none"
    assert prior["smoke_readonly_observation"]["data_bind_readonly"]
    watch = load(root / "finish-watch.json")
    smoke_script = repo / ".worktrees/ship/work/v24b-c21-013/smoke-solution1.py"
    assert sha(smoke_script) == watch["operation_sha256"]["work/v24b-c21-013/smoke-solution1.py"]
    assert "subprocess.run(['docker','rm',name],check=True" in smoke_script.read_text()
    log = handoff / "C/analysis-public/v26B-s1-cpu3-independent-kit.log"
    assert not log.exists()
    result = subprocess.run([sys.executable, "-m", "zaic_tools", "--split", "public_test", "--root", str(kit), "--validate", str(prediction_path)], cwd=kit / "public_test", capture_output=True, text=True, check=False, timeout=120)
    with log.open("x") as stream:
        stream.write(result.stdout + result.stderr)
    assert result.returncode == 0
    report = {
        "time": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(), "reviewer": "C", "status": "PASS_CPU3_AND_VM_RESTORATION_TAR_PENDING",
        "image_id": receipt["image_id"], "source_commit": notice["source_commit"], "sealed_release_sha256": receipt["release_sha256"],
        "smoke_receipt_sha256": sha(root / "cpu3-receipt.json"), "prediction_sha256": sha(prediction_path), "trace_sha256": sha(trace_path), "run_sha256": sha(root / "cpu3/submission.run.json"),
        "real_ToolEnv_reexecuted_samples": 3, "actual_calls_reexecuted": sum(row["actual_calls_reexecuted"] for row in details), "details": details, "outcome_pins": outcome_pins,
        "all_observations_and_final_hashes_match": True, "execution_errors": 0, "timeouts": 0, "kit_exit_code": result.returncode, "kit_log": str(log.relative_to(repo)), "kit_log_sha256": sha(log),
        "vm_restoration": {"receipt_sha256": sha(vm_path), "status": "RESTORED", "original_setting_values": vm["old"], "current_settings_match_original": True, "independent_live_memory_mib": live_memory_mib, "swap_note": "Original configured SwapMiB absence is restored. The receipt live_swap_mib is a prepare-time value; no new live swap probe is claimed."},
        "network_proof": {"C_running_container_metadata_previously_verified": True, "receipt": "outputs/handoff/v22/C/v26B-s1-static-prereview.json", "receipt_sha256": sha(handoff / "C/v26B-s1-static-prereview.json"), "network": "none", "input_mount_readonly": True, "terminal_container_removed_by_verified_B_success_path": True, "smoke_script_sha256": sha(smoke_script)},
        "script_sha256": sha(Path(__file__)), "tar_go": False,
        "scope": "Independent review of B's completed third CPU smoke, first-three input selection, parent-owned execution journals, ToolEnv reexecution and restored VM configuration. C loaded no model and started no container. CPU7200s diagnostic does not establish GPU30s timing or RTX5090 performance. Original failed attempts remain preserved. Export/load/tar inspection is pending.",
    }
    out = handoff / "C/v26B-s1-cpu3-independent-review.json"
    with out.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    ack = {key: report[key] for key in ("time", "status", "image_id", "source_commit", "real_ToolEnv_reexecuted_samples", "actual_calls_reexecuted", "all_observations_and_final_hashes_match", "execution_errors", "timeouts", "kit_exit_code", "tar_go", "scope")}
    ack.update(report=str(out.relative_to(repo)), report_sha256=sha(out), vm_restoration=report["vm_restoration"])
    patch(handoff / "C2B.json", {"v26_s1_cpu3_independent_review": ack, "updated_at": report["time"]})
    patch(handoff / "C2A.json", {"v26_S1_cpu3_independent_review": ack, "updated_at": report["time"]})
    print(json.dumps(ack))


if __name__ == "__main__":
    main()
