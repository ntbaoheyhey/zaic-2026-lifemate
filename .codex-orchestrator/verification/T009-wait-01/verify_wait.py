import hashlib, json, subprocess, sys
from pathlib import Path
sys.path.insert(0, "scripts")
from autopilot_state import atomic_write, now
base=Path(".codex-orchestrator/verification/T009-wait-01")
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def command(args):
 result=subprocess.run(args,text=True,capture_output=True,check=True)
 return result.stdout.strip()
s=json.loads(Path("outputs/autopilot-state.json").read_text())
assert command(["git","branch","--show-current"])=="codex/lifemate-autopilot"
assert not command(["git","status","--porcelain"])
job=next(j for j in s["running_jobs"] if j["id"]=="E3n-dev-A-gold-01")
processes=[]
for pid_key,identity_key in (("pid","identity"),("worker_pid","worker_identity")):
 actual=command(["ps","-p",str(job[pid_key]),"-o","lstart=,command="])
 assert actual==job[identity_key], (pid_key,"identity mismatch")
 processes.append({"pid":job[pid_key],"identity":actual,"verified":True})
base.joinpath("process-identity.log").write_text(json.dumps(processes,indent=2)+"\n")
tail=command(["tail","-n","5",job["log"]])
base.joinpath("e3n-tail-5.log").write_text(tail+"\n")
progress=sum(1 for line in Path(job["output"]).open() if line.strip())
preflight=json.loads(Path("research/lifemate/p4-training-asr-preflight-01.json").read_text())
split_hash=sha("outputs/splits.json")
assert split_hash==preflight["original_split_sha256"]=="5ebddbe4a99ba835766e06f1e033cc9df36d14ed19624f409bd2d8af9b96cfa4"
asr=next(j for j in s["queue"] if j["id"]=="P4-train-ASR-01")
assert "--resume" in asr["command"]
output=Path("outputs/p4-train-asr-01")
assert not output.exists(), "Existing ASR output requires a focused checkpoint audit"
journal=[json.loads(x) for x in Path("research/lifemate/experiments.jsonl").read_text().splitlines() if x.strip()]
asr_records=[r["id"] for r in journal if r["id"]=="P4-train-ASR-01"]
assert not asr_records
manifest=json.loads(Path("outputs/p4-training-partition-01/manifest.json").read_text())
assert manifest["provenance"]["original_manifest_sha256"]==split_hash
report={"task":"T009","status":"WAITING","at":now(),"head":command(["git","rev-parse","HEAD"]),"reason":"E3n owns the single model slot; ASR not launched.","blocking_job":job["id"],"processes":processes,"blocking_job_completed_rows":progress,"blocking_job_total_rows":152,"command":asr["command"],"asr_output_exists":False,"asr_completed_audio_files":0,"target_sources":1080,"target_audio_files":3516,"historical_preflight":"research/lifemate/p4-training-asr-preflight-01.json","provenance_check":{"original_split_sha256":split_hash,"manifest_sha256":sha("outputs/p4-training-partition-01/manifest.json"),"transcribe_script_sha256":sha("scripts/transcribe_training.py"),"historical_script_sha256":preflight["source_sha256"]["scripts/transcribe_training.py"],"full_current_model_audio_source_hash_check":"Required at launch; no model inference or full new preflight performed while slot busy."},"asr_final_journal_records":len(asr_records),"heldout":{"dev_b":s["dev_b_uses"],"validation":s["validation_uses"]},"no_model_launched":True,"recheck_after_s":2400,"protected_hashes":{str(p):sha(p) for p in [Path(".codex-orchestrator/queue.json"),Path("research/lifemate/experiments.jsonl"),Path("outputs/splits.json"),*sorted(Path("src/lifemate").glob("*.py")),Path("scripts/transcribe_training.py")]},"acceptance":{"1080_sources_3516_audio_with_hashes":"PENDING: ASR not started; historical metadata preflight only.","aggregate_report_committed_and_journal_appended":"PENDING: no ASR run to summarize or journal.","commit_pushed":"PENDING: waiting documentation will be committed and pushed; final ASR result commit remains pending."}}
atomic_write(base/"acceptance.json",report)
print("Status: WAITING; E3n supervisor/worker identities match recorded start and commands")
print("E3n progress:",progress,"/152; PID",job["pid"],"worker",job["worker_pid"])
print("ASR output absent; completed audio 0/3516; target sources 1080")
print("Original split hash and prepared-manifest reference match; --resume queued")
print("Historical ASR preflight source matches current:",report["provenance_check"]["transcribe_script_sha256"]==report["provenance_check"]["historical_script_sha256"])
print("Held-out unchanged:",s["dev_b_uses"],"/6 dev-B,",s["validation_uses"],"/2 validation")
print("ASR final journal rows:",len(asr_records),"; no run launched or journal row added")
print("All three task acceptance criteria remain pending; recheck 2400 seconds")
