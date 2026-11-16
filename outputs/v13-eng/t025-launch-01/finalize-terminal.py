import json,os,pathlib,sys,hashlib,shutil
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'scripts')
from kaggle_claims import edit_claims
P=pathlib.Path;root=P('outputs/v13-eng/t025-launch-01');job='v13-eng-t025-readiness-01'
def now():return datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(timespec='seconds')
c=next(x for x in json.loads(P('outputs/handoff/kaggle-claims.json').read_text())['claims'] if x['job']==job)
assert c['session']=='ENG' and c['status']=='running'
terminal=c['last_status'];assert any(s in terminal.upper() for s in ('COMPLETE','ERROR','CANCELLED')),terminal
assert shutil.disk_usage('.').free>=60*2**30
out=P('outputs/kaggle')/job/'terminal-results-01';assert out.exists()
directory=P(json.loads(P('kaggle/accounts.local.json').read_text())[c['account']]).expanduser();os.environ['KAGGLE_API_TOKEN']=(directory/'access_token').read_text().strip();os.environ['KAGGLE_CONFIG_DIR']=str(directory)
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate();assert (out/'probe.log').exists() and (out/'requirements.txt').exists()
q=api.quota_view().gpu_quota;remaining=(q.total_time_allowed-q.time_used).total_seconds()/3600
receipt={'time':now(),'status':terminal,'files':{str(p.relative_to(out)):{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in out.rglob('*') if p.is_file()},'remaining_gpu_h':remaining,'gpu_h_quota_delta':c['quota_at_claim']-remaining,'excluded':'all binary/model/checkpoint files; no intermediate state download'}
with (root/'terminal-receipt.json').open('x') as f:json.dump(receipt,f,indent=2);f.write('\n')
with edit_claims(handoff='research/lifemate/ENG-NOW.md') as d:
 c=next(x for x in d['claims'] if x['job']==job);assert c['session']=='ENG' and c['status']=='running';c.update(status='done' if 'COMPLETE' in terminal.upper() else 'failed',finished_at=now(),actual_gpu_hours=receipt['gpu_h_quota_delta'],results=str(out))
print(json.dumps({'terminal':terminal,'files':len(receipt['files']),'bytes':sum(v['bytes'] for v in receipt['files'].values()),'gpu_h':receipt['gpu_h_quota_delta']}))
