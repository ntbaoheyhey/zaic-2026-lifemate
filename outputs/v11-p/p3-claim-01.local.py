import json,os
from datetime import datetime,timedelta
from pathlib import Path
from autopilot_state import atomic_write,now,update_state
from kaggle_claims import edit_claims
from cuda_latency import digest
job=Path('outputs/kaggle/v11-p-retrieval-a152-01');inventory=Path('outputs/v11-p/p3-accounts-readiness-03');account='acc5';stamp=now()
assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused']
run=json.loads((job/'run.json').read_text());local=json.loads((job/'local-ready.json').read_text());assert run['status']=='PREPARED-NOT-PUSHED' and local['status']=='PASS';assert json.loads((job/'upload-data-audit.json').read_text())['status']=='PASS'
for name,key in [('kernel/notebook.ipynb','notebook_sha256'),('expected-package.json','frozen_package_sha256'),('dataset/bundle.tar.gz','archive_sha256')]:assert digest(job/name)==run[key]
pre=json.loads((job/'preflight-ready.json').read_text());assert pre['notebook_sha256']==run['notebook_sha256'] and len(pre['layouts'])==4 and all(x['passed'] for x in pre['layouts'])
cpu=json.loads((job/'cpu2/report.json').read_text());assert cpu['status']=='PASS' and cpu['total_environments']==cpu['total_actual_calls']==4 and cpu['payload_meta_sha256']==digest(job/'payload/package/package.json')
q={}
for p in inventory.glob('acc[1-8].json'):
 d=json.loads(p.read_text());assert (datetime.fromisoformat(stamp)-datetime.fromisoformat(d['checked_at'])).total_seconds()<600;q[d['account']]=float(next(x['remaining'] for x in d['requests']['quota']['data'] if x['resource']=='GPU').removesuffix('h'))
statuses=json.loads((inventory/'acc5-statuses.json').read_text());assert statuses['idle'] and len(statuses['statuses'])==48;assert (datetime.fromisoformat(stamp)-datetime.fromisoformat(statuses['time'])).total_seconds()<600
for role in ['llm','asr']:assert json.loads((inventory/f'acc5-{role}-metadata-check.json').read_text())['verified']
items=json.loads((inventory/'acc5-full-inventory.json').read_text())['rows'];owners={r['ref'].split('/')[0] for r in items};assert len(owners)==1;owner=owners.pop();kernel_id=owner+'/notebook-zaic26-'+job.name;dataset_id=owner+'/lifemate-'+job.name;assert all(r['ref']!=kernel_id for r in items)
prior=0
for p in Path('outputs/kaggle').glob('v11-p-retrieval-a152-*/run.json'):
 r=json.loads(p.read_text());prior+=int(bool(r.get('submitted_at')) and 'main-mmr-quota' in str(r.get('mac_qualification',{})))
assert prior<2
with edit_claims(handoff='research/lifemate/P-NOW.md') as d:\n blocked={c['account'] for c in d['claims'] if c.get('status') in {'claimed','running','unavailable'}};available=set(json.loads(Path('kaggle/accounts.local.json').read_text()))-blocked
 assert available<=set(q),'New account became free; refresh inventory first'
 assert account==max(available,key=lambda a:(q[a],a)) and q[account]>=run['gpu_hours_estimate']+3
 assert not any(c['job']==job.name for c in d['claims'])
 assert len({c['account'] for c in d['claims'] if c.get('session')=='P' and c.get('status') in ['claimed','running']})<3
 d['claims'].append({'account':account,'session':'P','job':job.name,'kernel_slug':kernel_id,'status':'claimed','claimed_at':stamp,'expected_end':(datetime.fromisoformat(stamp)+timedelta(hours=4,minutes=15)).isoformat(timespec='seconds'),'gpu_hours_estimate':4,'quota_remaining_at_claim':q[account],'note':'QualifiedMMRaudio+5.85996/CIlo-.06121/falseempty+2; frozen152E5+MMR,CPU2/preflight4/auditPASS;highestidlequota;LLM+ASRmetadataSHAverified;privateonly.'})
meta=json.loads((job/'kernel/kernel-metadata.json').read_text());assert meta['is_private'] is True;meta.update(id=kernel_id,dataset_sources=[dataset_id]);atomic_write(job/'kernel/kernel-metadata.json',meta)
meta=json.loads((job/'dataset/dataset-metadata.json').read_text());meta['id']=dataset_id;atomic_write(job/'dataset/dataset-metadata.json',meta)
run.update(account=account,claimed_at=stamp,quota_remaining_at_claim=q[account],kernel_slug=kernel_id);atomic_write(job/'run.json',run)
atomic_write(job/'selected-account-ready.json',{'time':stamp,'account':account,'kernel_id':kernel_id,'dataset_id':dataset_id,'quota':q,'inventory':str(inventory),'claim_status':'claimed','source_verified':True,'private':True})
def update(s):
 s['next_step']='Upload private P3dataset,waitready,push frozen E5/MMR notebook once';s['p2_v5']['phase']='v11-P3-claimed';s['p2_v5']['P3_job']=job.name
 s.setdefault('kaggle_jobs',[]).append({'id':job.name,'session':'P','account':account,'status':'PREPARED-NOT-PUSHED','slug':kernel_id.split('/')[1],'claimed_at':stamp,'gpu_budget_seconds':14400,'run_record':str(job/'run.json')});return s
update_state('outputs/autopilot-state.json',update)
print(json.dumps({'job':job.name,'account':account,'quota':q[account],'status':'claimed','prior_candidate_runs':prior}))
