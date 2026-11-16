import json,os,re,subprocess,sys
from datetime import datetime,timedelta
from pathlib import Path
from autopilot_state import atomic_write,now,update_state
from kaggle_claims import edit_claims
job=Path("outputs/kaggle/v11-p-retrieval-a152-01")
run=json.loads((job/"run.json").read_text())
assert datetime.fromisoformat(now())>=datetime.fromisoformat(run["next_status_after"]),"Too early"
assert run["status"] not in ["COMPLETE","ERROR","CANCELLED","CANCELED","CANCEL_ACKNOWLEDGED"]
assert not json.loads(Path("outputs/autopilot-state.json").read_text())["user_paused"]
account=run["account"]
folder=Path(json.loads(Path("kaggle/accounts.local.json").read_text())[account]).expanduser()
env={**os.environ,"KAGGLE_CONFIG_DIR":str(folder),"KAGGLE_API_TOKEN":(folder/"access_token").read_text().strip()}
stamp=now();receipt=job/("status-"+datetime.fromisoformat(stamp).strftime("%Y%m%d-%H%M%S")+".json")
assert not receipt.exists()
r=subprocess.run([str(Path("~/.kaggle-venv/bin/kaggle").expanduser()),"kernels","status",run["kernel_slug"]],env=env,capture_output=True,text=True,timeout=60)
m=re.search(r"\b(COMPLETE|ERROR|CANCELLED|CANCELED|RUNNING|QUEUED|CANCEL_ACKNOWLEDGED)\b",r.stdout.upper())
status=m.group(1) if r.returncode==0 and m else "UNKNOWN"
stamp=now();next_poll=(datetime.fromisoformat(stamp)+timedelta(minutes=10)).isoformat(timespec="seconds")
atomic_write(receipt,{"time":stamp,"account":account,"status":status,"exit":r.returncode,"stdout":r.stdout,"stderr":r.stderr})
terminal=status in ["COMPLETE","ERROR","CANCELLED","CANCELED","CANCEL_ACKNOWLEDGED"]
with edit_claims(handoff="research/lifemate/P-NOW.md") as d:
 own=[c for c in d["claims"] if c["job"]==job.name and c["session"]=="P"]
 assert len(own)==1 and own[0]["account"]==account
 own[0].update(last_status_at=stamp,next_status_after=next_poll,remote_status=status)
 if terminal:own[0].update(status="done" if status=="COMPLETE" else "failed",finished_at=stamp,note=own[0].get("note","")+" Terminal confirmed; actualGPUhours pending runtimeartifact.")
run.update(status=status,last_status_at=stamp,next_status_after=next_poll,last_status_receipt=str(receipt));atomic_write(job/"run.json",run)
def update(s):
 record=next(x for x in s["kaggle_jobs"] if x["id"]==job.name);record.update(status=status,last_status_at=stamp,next_status_after=next_poll)
 return s
update_state("outputs/autopilot-state.json",update)
p=Path("research/lifemate/P-NOW.md");lines=p.read_text().splitlines();lines=[f"- P3 {job.name} {account}: E5+MMR152/arm;{status} {stamp[11:19]};poll>={next_poll[11:19]};budget4h." if line.startswith("- P3 v11-p-retrieval") else line for line in lines];tmp=p.with_suffix(".tmp");tmp.write_text("\n".join(lines)+"\n");tmp.replace(p)
print(json.dumps({"status":status,"receipt":str(receipt),"next_status_after":next_poll}))
