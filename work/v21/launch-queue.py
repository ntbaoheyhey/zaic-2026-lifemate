"""Launch each pre-registered measurement once and commit its immediate receipt."""
import json,subprocess,sys
from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
clock=lambda:datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
queue=[('acc11','v21-i22-a050-a152-01'),('acc14','v21-i22-a070-a152-01'),('acc15','v21-i22-public-p0-r02'),('acc16','v21-i22-public-p1-r02'),('acc12','v21-i15-a070-a152-01')]
for account,job in queue:
 receipt=Path('outputs/kaggle')/job/'launch/privacy.json'
 if receipt.exists():
  print(json.dumps({'job':job,'already_launched':True}),flush=True);continue
 now=clock();p=Path('research/lifemate/V21-NOW.md');lines=p.read_text().splitlines()
 lines[7]=f'Next:launch {account}/{job};expected outputs/kaggle/{job}/collected;check {(now+timedelta(minutes=15)).strftime("%H:%M")}VN.'
 lines[-1]='Updated '+now.isoformat();p.write_text('\n'.join(lines)+'\n')
 log=Path('work/v21')/(job+'-launch.log')
 with log.open('w') as f:r=subprocess.run([sys.executable,'work/v21/launch-inference.py',account,job],stdout=f,stderr=subprocess.STDOUT)
 if r.returncode:
  print(json.dumps({'job':job,'launch_exit':r.returncode,'log':str(log)}),flush=True);continue
 assert json.loads(receipt.read_text())['verified_private']
 now=clock();claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims'];c=next(c for c in claims if c['job']==job)
 p=Path('research/lifemate/V21-NOW.md');lines=p.read_text().splitlines();running=[c['account']+':'+c['job'] for c in claims if c['status']=='running'];lines[1]='RUNNING '+','.join(running);lines[7]='Next:continue remaining inference launches and P2 implementation;check running claims every15min.';lines[-1]='Updated '+now.isoformat();p.write_text('\n'.join(lines)+'\n')
 evidence=str(receipt)
 Path('outputs/handoff/v20/RESULTS.jsonl').open('a').write(json.dumps({'time':now.isoformat(),'run_id':job,'status':'LAUNCHED','account':account,'cap_hours':c['gpu_hours_estimate'],'evidence':evidence})+'\n')
 Path('research/lifemate/V20-FINDINGS.jsonl').open('a').write(json.dumps({'id':job+'-launched','time':now.isoformat(),'claim':f'{job} first private version launched on{account};fresh idle/quota/source reads and shared claim lock passed;group Editor verified. Cap{c["gpu_hours_estimate"]}h;no new score or promotion.','evidence':evidence,'status':'confirmed'})+'\n')
 p=Path('outputs/handoff/v20/BOARD.md');p.write_text(p.read_text().replace('| '+job+' |','| '+job+' | LAUNCHED '+now.strftime('%H:%M')+';'))
 subprocess.run(['git','add','research/lifemate/V21-NOW.md','research/lifemate/V20-FINDINGS.jsonl'],check=True)
 subprocess.run(['git','add','-u','outputs/handoff/v20/BOARD.md','outputs/handoff/v20/RESULTS.jsonl'],check=True)
 subprocess.run(['git','commit','-m','v21: launch '+job],check=True,stdout=subprocess.DEVNULL)
 print(json.dumps({'job':job,'account':account,'launched':True,'cap_hours':c['gpu_hours_estimate']}),flush=True)
