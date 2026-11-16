import concurrent.futures as cf
import datetime as dt
import json, os, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now, update_state
from kaggle_claims import edit_claims
root=Path('outputs/kaggle/v9-p-main-pair-a152-03');job=root.name
run=json.loads((root/'run.json').read_text());pre=json.loads((root/'preflight-ready.json').read_text())
assert len(pre['layouts'])==4 and all(v['passed'] for v in pre['layouts']) and pre['notebook_sha256']==run['notebook_sha256']
assert len((root/'cpu2.log').read_text().splitlines())==3
assert '"parse": "PASS"' in (root/'frozen-cli.local.log').read_text()
assert not run.get('submitted_at')
accounts=json.loads(Path('kaggle/accounts.local.json').read_text());cli=str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
meta=json.loads((root/'kernel/kernel-metadata.json').read_text())
def call(account,args,tag):
    cached=root/(account+'-'+tag+'.local.json')
    if cached.exists():
        prior=json.loads(cached.read_text())
        if prior['exit']!=0 and tag.startswith('status-') and '404 Client Error' in prior['stderr']:return 'NO_SESSION_404'
        assert prior['exit']==0,(account,tag,'cached error')
        return prior['stdout']
    c=Path(accounts[account]).expanduser();env=dict(os.environ,KAGGLE_CONFIG_DIR=str(c),KAGGLE_API_TOKEN=(c/'access_token').read_text().strip())
    r=subprocess.run([cli,*args],env=env,capture_output=True,text=True,timeout=55)
    atomic_write(root/(account+'-'+tag+'.local.json'),dict(at=now(),exit=r.returncode,stdout=r.stdout,stderr=r.stderr))
    if r.returncode!=0 and tag.startswith('status-') and '404 Client Error' in r.stderr:return 'NO_SESSION_404'
    assert r.returncode==0,(account,tag,r.stderr[-300:])
    return r.stdout
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
blocked={c['account'] for c in claims if c['status'] in {'claimed','running','unavailable'}}
available=sorted(set(accounts)-blocked)
def quota(a):
    q=json.loads(call(a,['quota','--format','json'],'quota'))
    return a,float(next(x for x in q if x['resource']=='GPU')['remaining'].rstrip('h'))
with cf.ThreadPoolExecutor(max_workers=4) as pool:quotas=dict(pool.map(quota,available))
terminal={}
for p in Path('outputs/kaggle/v9-p-account-check-02').glob('*inventory-status*.local.json'):
    d=json.loads(p.read_text());m=re.search(r'([^\s]+/[^\s]+) has status [\"\']?(?:KernelWorkerStatus\.)?([A-Z_]+)',d['stdout'])
    if m and m[2] in {'COMPLETE','ERROR','CANCELLED'}:terminal[m[1]]=d['at']
for c in claims:
    if c['status'] in {'done','failed'} and '/' in c.get('kernel_slug',''):
        stamp=c.get('completed_at') or c.get('finished_at')
        if stamp:terminal[c['kernel_slug']]=stamp
# P run01 was fully reconciled and journaled; use its terminal evidence.
old=json.loads(Path('outputs/kaggle/v9-p-main-pair-a152-01/run.json').read_text())
terminal['thvy2507/notebook-zaic26-v9-p-main-pair-a152-01']=old['completed_at']
chosen=None
for a in sorted(quotas,key=lambda x:(-quotas[x],x)):
    if quotas[a]<6:continue
    items=json.loads(call(a,['kernels','list','--mine','--page-size','200','--sort-by','dateRun','--format','json'],'inventory'))
    assert len(items)<100
    assert not any(job in x['ref'] for x in items),'Existing retry job; reconcile instead'
    idle=True;checks=[]
    for i,x in enumerate(items):
        ref=x['ref'];started=dt.datetime.fromisoformat(x['lastRunTime'].replace('Z','+00:00')) if x.get('lastRunTime') else None
        if started and not started.tzinfo:started=started.replace(tzinfo=dt.timezone.utc)
        if ref in terminal and (not started or dt.datetime.fromisoformat(terminal[ref])>=started):
            checks.append(dict(ref=ref,status='terminal-cached',at=terminal[ref]));continue
        r=call(a,['kernels','status',ref],'status-'+str(i));m=re.search(r'KernelWorkerStatus\.([A-Z_]+)',r);status=m[1] if m else 'UNKNOWN'
        if r=='NO_SESSION_404' and started and (dt.datetime.now(dt.timezone.utc)-started).days>2:status='NO_RECENT_SESSION_404'
        checks.append(dict(ref=ref,status=status,at=now(),last_run=x.get('lastRunTime')))
        if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED','NO_RECENT_SESSION_404'}:idle=False
    if not idle:continue
    for i,ref in enumerate(meta['kernel_sources']):
        files=json.loads(call(a,['kernels','files',ref,'--page-size','200','--format','json'],'source-'+str(i)))
        assert files,'Empty source'
    chosen=dict(account=a,owner=items[0]['ref'].split('/')[0],quota_remaining=quotas[a],eligible_quotas=quotas,checks=checks,private_sources_readable=True)
    break
assert chosen,'No eligible account'
a=chosen['account'];owner=chosen['owner'];stamp=now()
with edit_claims(handoff='research/lifemate/HANDOFF.md') as d:
    assert not any(c['account']==a and c['status'] in {'claimed','running','unavailable'} for c in d['claims'])
    assert not any(c['job']==job for c in d['claims'])
    assert len({c['account'] for c in d['claims'] if c.get('session')=='P' and c['status'] in {'claimed','running'}})<3
    d['claims'].append(dict(account=a,session='P',job=job,kernel_slug=owner+'/notebook-zaic26-'+job,status='claimed',claimed_at=stamp,expected_end=(dt.datetime.fromisoformat(stamp)+dt.timedelta(hours=3.3)).isoformat(timespec='seconds'),gpu_hours_estimate=3,quota_remaining_at_claim=quotas[a],note='V2 fresh retry after frozen CLI compatibility fix; CPU2 exact pip and preflight4 PASS; highest eligible quota; both private model sources readable.'))
chosen['inventory_note']='Recent runs individually terminal; old August/September unversioned sessions return404, recorded separately; no active session found.';chosen['claimed_at']=stamp;atomic_write(root/'selected-account-ready.local.json',chosen)
meta.update(id=owner+'/notebook-zaic26-'+job,dataset_sources=[owner+'/lifemate-'+job]);atomic_write(root/'kernel/kernel-metadata.json',meta)
dataset=json.loads((root/'dataset/dataset-metadata.json').read_text());dataset['id']=meta['dataset_sources'][0];atomic_write(root/'dataset/dataset-metadata.json',dataset)
run.update(status='PREPARED-NOT-PUSHED',account=a,claimed_at=stamp,preflight=pre,gpu_budget_seconds=10800,gpu_hours_estimate=3,quota_remaining_at_claim=quotas[a]);atomic_write(root/'run.json',run)
def update(s):
    assert s['user_paused'] is False
    s['v9_P'].update(stage='V2-retry03-claimed;V4-Mac-audio-running',prepared_job=job,cpu2='PASS structural exact Kaggle requirements',preflight_layouts=4,implementation_commit=run['source_commit'])
    s['kaggle_jobs'].append(dict(id=job,session='P',account=a,status='PREPARED-NOT-PUSHED',slug=meta['id'].split('/')[1],claimed_at=stamp,gpu_budget_seconds=10800,run_record=str(root/'run.json')))
    return s
update_state('outputs/autopilot-state.json',update)
p=Path('research/lifemate/P-NOW.md');lines=p.read_text().splitlines();lines[0]='# P-NOW — v9 ACTIVE, '+stamp
lines[7]=f'V2 retry03 CLAIMED {a},quota{quotas[a]:.2f}h lúc{stamp};CPU2+CLI frozen+preflight4 PASS;tiếp dataset private rồi push một lần.'
lines[8]='Notebook '+meta['id']+'; chưa push; đã kiểm nguồn main+ASR đủ quyền.'
lines[10]='notebookSHA '+run['notebook_sha256']+';run.json tại '+str(root)
lines[19]='V2 retry03 claim xong;upload dataset private, chờ ready, push notebook một lần;giữ source đã đóng băng.'
p.write_text('\n'.join(lines)+'\n')
print(json.dumps(dict(job=job,account=a,quota=quotas[a],claim_at=stamp,cpu2='PASS',frozen_cli='PASS',preflight=4)),flush=True)
