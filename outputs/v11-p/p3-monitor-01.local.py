"""Monitor the already-pushed P3 job, then download and score terminal output."""
import json,os,subprocess,time
from datetime import datetime,timedelta
from pathlib import Path
from autopilot_state import atomic_write,now
job=Path("outputs/kaggle/v11-p-retrieval-a152-01");base=Path("outputs/v11-p")
lock=job/"local-monitor.lockdir";lock.mkdir()
record=job/"local-monitor-01.json";assert not record.exists()
python=".venv/bin/python";env={**os.environ,"PYTHONPATH":"scripts:src"}
meta={"time":now(),"pid":os.getpid(),"status":"running","model_loaded":False,"remote_job":job.name}
atomic_write(record,meta)
def stage(name,command):
 log=job/(name+"-01.log");assert not log.exists()
 with log.open("x") as f:r=subprocess.run(command,env=env,stdout=f,stderr=subprocess.STDOUT)
 print(json.dumps({"time":now(),"stage":name,"exit":r.returncode,"log":str(log)}),flush=True)
 assert r.returncode==0,"Stage failed: "+name
try:
 while True:
  state=json.loads(Path("outputs/autopilot-state.json").read_text())
  if state.get("user_paused",state.get("p2_v5",{}).get("user_paused")):
   meta.update(status="paused-no-remote-cancel",finished_at=now());break
  run=json.loads((job/"run.json").read_text())
  if run["status"] in {"COMPLETE","ERROR","CANCELLED","CANCELED","CANCEL_ACKNOWLEDGED"}:
   stage("terminal-download",[python,str(base/"p3-terminal-download-01.local.py")])
   if run["status"]=="COMPLETE":
    stage("terminal-score",[python,"scripts/score_retrieval_audio.py","--job",str(job),"--results",str(job/"results"),"--root","../../../Downloads/train+public_test","--output",str(job/"score-01.json")])
   meta.update(status="terminal-review-required",remote_status=run["status"],finished_at=now());break
  deadline=datetime.fromisoformat(run["submitted_at"])+timedelta(seconds=run["gpu_budget_seconds"]+1200)
  if datetime.fromisoformat(now())>deadline:
   meta.update(status="attention-runtime-exceeded",finished_at=now());break
  due=datetime.fromisoformat(run["next_status_after"])
  seconds=(due-datetime.fromisoformat(now())).total_seconds()
  if seconds>0:
   time.sleep(min(30,seconds));continue
  r=subprocess.run([python,str(base/"p3-status-01.local.py")],env=env,capture_output=True,text=True)
  print(json.dumps({"time":now(),"poll_exit":r.returncode,"output":r.stdout.strip(),"error":r.stderr[-1000:]}),flush=True)
  assert r.returncode==0,"Status helper failed"
except BaseException as exc:
 meta.update(status="error",error=type(exc).__name__+": "+str(exc),finished_at=now());raise
finally:
 atomic_write(record,meta);lock.rmdir();print(json.dumps(meta),flush=True)
