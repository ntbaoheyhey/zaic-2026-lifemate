"""Download only P3 terminal logs/metadata/predictions; never model weights."""
import json,os,shutil,subprocess
from pathlib import Path
from autopilot_state import atomic_write,now
from cuda_latency import digest
job=Path("outputs/kaggle/v11-p-retrieval-a152-01")
run=json.loads((job/"run.json").read_text())
assert run["status"] in {"COMPLETE","ERROR","CANCELLED","CANCELED","CANCEL_ACKNOWLEDGED"},"Require terminal status"
state=json.loads(Path("outputs/autopilot-state.json").read_text())
assert not state.get("user_paused",state.get("p2_v5",{}).get("user_paused"))
assert shutil.disk_usage(".").free>=120*2**30
status=json.loads(Path(run["last_status_receipt"]).read_text());assert status["status"]==run["status"] and status["exit"]==0
receipt=job/"terminal-download-01.json";attempt=job/"terminal-download-01-attempt.json";target=job/"results"
assert not any(p.exists() for p in [receipt,attempt,target]),"Inspect existing attempt; never blind overwrite"
folder=Path(json.loads(Path("kaggle/accounts.local.json").read_text())[run["account"]]).expanduser()
env={**os.environ,"KAGGLE_CONFIG_DIR":str(folder),"KAGGLE_API_TOKEN":(folder/"access_token").read_text().strip()}
pattern=r"^(paired-retrieval/[^/]+\.(json|jsonl)|[^/]+\.log|package\.json|paired-retrieval-requirements\.txt)$"
command=[str(Path("~/.kaggle-venv/bin/kaggle").expanduser()),"kernels","output",run["kernel_slug"]+"/1","-p",str(target),"--file-pattern",pattern]
atomic_write(attempt,{"time":now(),"status":run["status"],"account":run["account"],"pattern":pattern,"kernel_version":1})
r=subprocess.run(command,env=env,text=True,capture_output=True,timeout=180)
files={str(p.relative_to(target)):{"bytes":p.stat().st_size,"sha256":digest(p)} for p in target.rglob("*") if p.is_file()}
atomic_write(receipt,{"time":now(),"exit":r.returncode,"stdout":r.stdout,"stderr":r.stderr,"files":files,"bytes":sum(v["bytes"] for v in files.values())})
assert r.returncode==0,"Inspect download receipt"
assert not any(Path(k).suffix in [".safetensors",".bin",".pt",".pth"] for k in files)
print(json.dumps({"status":run["status"],"files":len(files),"bytes":sum(v["bytes"] for v in files.values()),"receipt":str(receipt)}))
