import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "scripts")
from autopilot_state import atomic_write, now
from launch_job import active, process_identity

E = Path(".codex-orchestrator/verification/T011-launch-01")
state = json.loads(Path("outputs/autopilot-state.json").read_text())
plan = json.loads(Path("research/lifemate/g2-audio-plan-01.json").read_text())
before = json.loads((E / "preflight.json").read_text())
receipt = json.loads((E / "job-identity.json").read_text())

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()

checks = {}
checks["branch"] = git("branch", "--show-current") == "codex/lifemate-autopilot"
checks["splits_unchanged"] = sha("outputs/splits.json") == before["splits_sha256"]
checks["queue_read_only"] = sha(".codex-orchestrator/queue.json") == before["queue_sha256"]
checks["user_prompt_unchanged"] = sha("research/lifemate/codex-cli-resume-prompt.md") == before["user_prompt_sha256"]
checks["budgets_unchanged"] = state["dev_b_uses"] == 2 and state["validation_uses"] == 0
checks["handoff_length"] = len(Path("research/lifemate/HANDOFF.md").read_text().splitlines()) <= 150
checks["live_source_unchanged"] = all(sha(p) == h for p, h in plan["source_sha256"].items())
checks["snapshot_source_unchanged"] = all(sha(Path(plan["source_snapshot"]) / "lifemate" / Path(p).name) == h for p, h in plan["source_sha256"].items())
checks["scripts_unchanged"] = all(sha(p) == h for p, h in plan["script_sha256"].items())
checks["snapshot_scripts_unchanged"] = all(sha(Path(plan["source_snapshot"]) / "scripts" / Path(p).name) == h for p, h in plan["script_sha256"].items())
checks["local_provenance_unchanged"] = sha(plan["local_provenance"]) == plan["local_provenance_sha256"]
checks["no_pause"] = not state["user_paused"] and not Path(".codex-orchestrator/STOP").exists()
job = receipt["job"]
checks["single_recorded_job"] = len(state["running_jobs"]) == 1 and state["running_jobs"][0]["id"] == job["id"]
checks["supervisor_identity"] = process_identity(job["pid"]) == job["identity"]
checks["worker_identity"] = process_identity(job["worker_pid"]) == job["worker_identity"]
checks["job_active"] = active(job)
meta = json.loads(Path("outputs/g2-control-dev-a-audio-01.run.json").read_text())
checks["mode_samples_ids"] = meta["mode"] == "live-audio" and meta["samples"] == 152 and meta["selection_sha256"] == plan["selection_sha256"]
checks["run_source"] = meta["source_sha256"] == {Path(k).name: v for k, v in plan["source_sha256"].items()}
checks["live_asr_enabled"] = meta["config"]["asr_model"].endswith("qwen3-asr-0.6b-8bit") and meta["config"]["transcripts"] is None
checks["control_config"] = meta["config"]["controller"] == "baseline" and meta["config"]["timeout"] == 30 and meta["config"]["max_tokens"] == 256 and meta["config"]["context_limit"] == 16384
checks["flags_off"] = all(not meta["config"][k] for k in ("ask_continues", "recheck_empty_done", "compact_tool_spec", "ask_policy_fix", "normalize_arguments"))
checks["resume_enabled"] = "--resume" in job["cmd"]
checks["reservation_matches"] = state["reserved_runs"][job["id"]]["fingerprint"] == receipt["fingerprint"]
checks["candidate_not_launched"] = not Path(plan["members"][1]["output"]).exists() and plan["members"][1]["id"] not in state["reserved_runs"]
journal_bytes = Path("research/lifemate/experiments.jsonl").read_bytes()
old_journal = subprocess.check_output(["git", "show", plan["source_commit"] + ":research/lifemate/experiments.jsonl"])
checks["journal_history_preserved"] = journal_bytes.startswith(old_journal) and hashlib.sha256(old_journal).hexdigest() == before["journal_sha256_before"]
events = [json.loads(x) for x in journal_bytes.decode().splitlines()]
checks["journal_unique"] = len(events) == len({x["id"] for x in events})
checks["launch_journal_once"] = sum(x["id"] == job["id"] + "-launch-01" for x in events) == 1
checks["reservation_journal_once"] = sum(x["id"] == job["id"] + "-reservation-01" for x in events) == 1
checks["full_tests"] = "Ran 228 tests" in (E / "unittest.log").read_text() and (E / "unittest.log").read_text().rstrip().endswith("OK")
checks["ruff_lint"] = "All checks passed!" in (E / "ruff-check.log").read_text()
checks["ruff_format"] = "106 files already formatted" in (E / "ruff-format.log").read_text()
audit = json.loads(Path(plan["tensor_audit"]).read_text())
checks["model_counts"] = audit["under_strict_limits"] and audit["declared_total"] < 6_000_000_000 and audit["conservative_total_including_quantization_auxiliary"] < 6_000_000_000
releases = json.loads(Path("research/lifemate/g2-model-release-provenance-01.json").read_text())
checks["model_releases"] = len(releases["models"]) == 2 and all(r["predates_cutoff"] and "apache-2.0" in r["manifest_license"].lower() for r in releases["models"])
checks["local_artifacts_ignored"] = subprocess.run(["git", "check-ignore", plan["local_provenance"], plan["members"][0]["output"], plan["source_snapshot"]], stdout=subprocess.DEVNULL).returncode == 0
counts = {}
for suffix in (".jsonl", ".traces.jsonl"):
    f = Path("outputs/g2-control-dev-a-audio-01" + suffix)
    counts[suffix] = sum(1 for line in f.open() if line.strip()) if f.exists() else 0
postpush = "--postpush" in sys.argv
head = git("rev-parse", "HEAD")
remote = git("ls-remote", "origin", "refs/heads/codex/lifemate-autopilot").split()[0]
if postpush:
    checks["commit_pushed"] = head == remote
    checks["tracked_tree_clean"] = not git("status", "--porcelain")
    files = git("show", "--pretty=format:", "--name-only", "HEAD").splitlines()
    checks["aggregate_files_only"] = set(files) <= {"research/lifemate/HANDOFF.md", "research/lifemate/experiments.jsonl", "research/lifemate/g2-control-audio-launch-01.json"}
criteria = [
    {"criterion": "E7 and control-audio runs with summaries and bootstrap", "status": "PENDING", "evidence": "Control running; candidate not started. No scores or bootstrap claimed."},
    {"criterion": "E8 report with gold-absent vs asr-lost", "status": "PENDING", "evidence": "Candidate live ASR not available yet; planned offline audit only."},
    {"criterion": "G2 decision recorded in journal + research/lifemate/", "status": "PENDING", "evidence": "Gate not decided. Preparation, reservation and launch only journaled."},
    {"criterion": "Commit pushed", "status": "PASS" if postpush and head == remote else "PENDING", "evidence": {"head": head, "remote": remote, "preparation_commit": receipt["preparation_commit"]}},
]
report = {"at": now(), "task": "T011", "status": "WAITING", "checks": checks, "checks_passed": sum(checks.values()), "checks_total": len(checks), "progress": counts, "acceptance_criteria": criteria, "job": {"id": job["id"], "pid": job["pid"], "worker_pid": job["worker_pid"], "started": job["started"], "worker_log": job["log"]}, "recheck_after_s": 2400}
target = E / ("acceptance.json" if postpush else "acceptance-precommit.json")
assert not target.exists()
atomic_write(target, report)
print(json.dumps({"status": "WAITING", "checks_passed": sum(checks.values()), "checks_total": len(checks), "failed": [k for k,v in checks.items() if not v], "criteria": [{"criterion": c["criterion"], "status": c["status"]} for c in criteria], "progress": counts}))
assert all(checks.values())
