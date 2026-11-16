import json
from datetime import datetime,timedelta
from pathlib import Path
from autopilot_state import atomic_write,now,update_state
from kaggle_claims import edit_claims
from cuda_latency import digest
stamp=now();base=Path('outputs/v11-p/p5-accounts-readiness-01')
assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused']
quota={}
for p in Path('outputs/v11-p/p5-accounts-readiness-02').glob('acc[1-8].json'):
 d=json.loads(p.read_text());assert (datetime.fromisoformat(stamp)-datetime.fromisoformat(d['checked_at'])).total_seconds()<600
 quota[d['account']]=float(next(x['remaining'] for x in d['requests']['quota']['data'] if x['resource']=='GPU').removesuffix('h'))
records=[]
for index,account in enumerate(['acc6','acc8']):
 job=Path(f'outputs/kaggle/v11-p-mmr-public-p{index}-01');run=json.loads((job/'run.json').read_text());ready=json.loads((job/'local-ready.json').read_text());assert run['status']=='prepared' and ready['status']=='PASS'
 assert ready['notebook_sha256']==digest(job/'kernel/notebook.ipynb')==run['notebook_sha256'];assert ready['archive_sha256']==digest(job/'dataset/bundle.tar.gz')==run['archive_sha256']
 statuses=json.loads((base/f'{account}-statuses.json').read_text());assert statuses['idle'] and (datetime.fromisoformat(stamp)-datetime.fromisoformat(statuses['time'])).total_seconds()<600
 for role in ['asr','llm']:assert json.loads((base/f'{account}-{role}-metadata-check.json').read_text())['verified']
 meta=json.loads((job/'kernel/kernel-metadata.json').read_text());assert meta['is_private'] is True
 inventory=json.loads((base/f'{account}-full-inventory.json').read_text())['rows'];assert all(x['ref']!=meta['id'] for x in inventory)
 assert {x['ref'].split('/')[0] for x in inventory}=={meta['id'].split('/')[0]}
 records.append((job,run,account,meta))
with edit_claims(handoff='research/lifemate/P-NOW.md') as d:
 blocked={c['account'] for c in d['claims'] if c.get('status') in ['claimed','running','unavailable']}
 available=set(json.loads(Path('kaggle/accounts.local.json').read_text()))-blocked;assert available<=set(quota)
 assert len({c['account'] for c in d['claims'] if c.get('session')=='P' and c.get('status') in ['claimed','running']})+2<=3
 for job,run,account,meta in records:
  assert account==max(available,key=lambda a:(quota[a],a)) and quota[account]>=7
  assert not any(c['job']==job.name for c in d['claims'])
  d['claims'].append({'account':account,'session':'P','job':job.name,'kernel_slug':meta['id'],'status':'claimed','claimed_at':stamp,'expected_end':(datetime.fromisoformat(stamp)+timedelta(hours=4,minutes=15)).isoformat(timespec='seconds'),'gpu_hours_estimate':4,'quota_remaining_at_claim':quota[account],'note':'P5 retainedMMR part317;CPU2/preflight4/privacy/hash/sourcePASS;highestquota idle verified;private.'});available.remove(account)
for job,run,account,meta in records:
 run.update(account=account,session='P',claimed_at=stamp,kernel_slug=meta['id'],gpu_budget_seconds=14400,gpu_hours_estimate=4,quota_remaining_at_claim=quota[account]);atomic_write(job/'run.json',run)
def state(s):
 s['next_step']='Upload/push two private MMR public317 shards, then verify terminal outputs and collect634'
 for job,run,account,meta in records:s.setdefault('kaggle_jobs',[]).append({'id':job.name,'account':account,'session':'P','status':'CLAIMED','run_record':str(job/'run.json'),'claimed_at':stamp})
 return s
update_state('outputs/autopilot-state.json',state)
print(json.dumps({'claimed':[{'job':j.name,'account':a,'quota':quota[a]} for j,r,a,m in records],'time':stamp}))
