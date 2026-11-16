import datetime as dt,json,os,subprocess,tempfile
from pathlib import Path
stamp=dt.datetime.now().astimezone().isoformat(timespec="seconds")
s=json.loads(Path("outputs/autopilot-state.json").read_text())
if s.get("user_paused"):raise SystemExit("USER_PAUSED")
for j in s.get("kaggle_jobs",[]):
 if j.get("session")=="P" and j.get("status") in {"RUNNING","QUEUED","UNKNOWN"}:
  r=json.loads((Path("outputs/kaggle")/j["id"]/"run.json").read_text())
  if dt.datetime.fromisoformat(stamp)>=dt.datetime.fromisoformat(r["next_status_after"]):
   subprocess.run(["python3","outputs/kaggle/v9-p-status-v3.local.py",j["id"]],check=True)
for j in s.get("running_jobs",[]):
 b=Path("outputs")/j["id"];run=json.loads(Path(str(b)+".run.json").read_text())
 n=sum(1 for _ in Path(str(b)+".jsonl").open())
 alive=subprocess.run(["ps","-p",str(j["pid"]),"-o","pid="],capture_output=True,text=True).returncode==0
 print(json.dumps(dict(at=stamp,job=j["id"],rows=n,total=run["samples"],status=run["status"],alive=alive,deadline=j["deadline"])),flush=True)
 p=Path("research/lifemate/P-NOW.md");lines=p.read_text().splitlines()
 lines[0]="# P-NOW — v9 ACTIVE, "+stamp
 for i,line in enumerate(lines):
  if line.startswith("V5 Mac "+j["id"]):
   lines[i]=f"V5 Mac {j['id']} {run['status'].upper()} {n}/{run['samples']} lúc{stamp};PID{j['pid']},deadline {j['deadline']};timeout60,control V4 cùng nền."
 assert len(lines)<=30
 fd,tmp=tempfile.mkstemp(dir=p.parent,prefix=".P-NOW-")
 with os.fdopen(fd,"w") as f:f.write("\n".join(lines)+"\n");f.flush();os.fsync(f.fileno())
 os.replace(tmp,p)
 if dt.datetime.fromisoformat(stamp)>=dt.datetime.fromisoformat(j["deadline"]):print("ATTENTION_LOCK_DEADLINE")
