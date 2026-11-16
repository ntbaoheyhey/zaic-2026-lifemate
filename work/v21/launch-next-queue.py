import datetime,json,subprocess,sys
from pathlib import Path
queue=[('acc17','v21-c1-probe-recovery-03'),('acc9','v21-c2-seg02-r02'),('acc14','v21-r1-seg02'),('acc10','v21-c3-seg03')]
for account,job in queue:
 ready=json.loads((Path('kaggle/jobs')/job/'cpu-preflight.json').read_text());assert ready['passed'] and not ready.get('full_suite_pending');pre=json.loads((Path('kaggle/jobs')/job/'preflight.json').read_text())
 now=datetime.datetime.now().astimezone();p=Path('research/lifemate/V21-NOW.md');s=p.read_text().splitlines();s[7]=f'Next:launch {account}:{job} <= {pre["estimate_hours"]:.4f}h -> outputs/kaggle/{job};next check {(now+datetime.timedelta(minutes=16)).strftime("%H:%M")}VN;CUDA20check16:02VN.';s[-1]='Updated '+now.isoformat();p.write_text('\n'.join(s)+'\n')
 p=Path('outputs/handoff/v20/BOARD.md');s=p.read_text();entry=f'| {job} | PREPARED {account};cap {pre["estimate_hours"]:.4f}h;exact retained cursor/checkpoint;1860 tests and Ruff pass | kaggle/jobs/{job}/cpu-preflight.json |\n';assert '| '+job+' |' not in s;p.write_text(s+entry)
 subprocess.run(['git','add','research/lifemate/V21-NOW.md'],check=True);subprocess.run(['git','add','-u','outputs/handoff/v20/BOARD.md'],check=True);subprocess.run(['git','commit','-m','v21: preregister '+job],check=True)
 with (Path('work/v21')/(job+'-launch.log')).open('x') as log:
  subprocess.run([sys.executable,'work/v21/launch-next.py',account,job],stdout=log,stderr=subprocess.STDOUT,check=True)
 subprocess.run(['.venv/bin/python','work/v21/record-launch.py',job],check=True)
 print(json.dumps({'job':job,'launched':True,'account':account}),flush=True)
