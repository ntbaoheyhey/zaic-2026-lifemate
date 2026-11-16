import importlib.util
import json
import sys
from datetime import datetime,timedelta
from pathlib import Path
from autopilot_state import atomic_write,now,update_state
from check_training_jobs import poll
from kaggle_claims import edit_claims

spec=importlib.util.spec_from_file_location('onboard',Path('outputs/kaggle/v72-b-onboard.local.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def collect(account,phase):
    job=f'v72-b-{account}-{phase}-smoke-01'
    root=Path('outputs/kaggle')/job
    outcome=poll('outputs/train-state.json',job,now())
    print(json.dumps(outcome),flush=True)
    if outcome.get('status')!='COMPLETE':return
    s=json.loads(Path('outputs/train-state.json').read_text())
    entry=next(j for j in s['kaggle_jobs'] if j['id']==job)
    if entry.get('results_verified'):return
    meta=json.loads((root/'kernel/kernel-metadata.json').read_text())
    r=m.cli(account,['kernels','output',meta['id'],'-p',str(root/'results'),'--file-pattern','account-smoke.json','--quiet'],root/'download.local.log')
    assert r.returncode==0
    result=json.loads((root/'results/account-smoke.json').read_text())
    assert all(result[k]==v for k,v in {'job_id':job,'account':account,'phase':phase,'platform':'kaggle','status':'complete','model_loaded':False}.items())
    assert result['elapsed_seconds']<=300
    if phase=='gpu':
        assert result['gpu_count']==2 and all('T4' in n for n in result['gpu_names']) and result['internet_ok'] is True
    q=m.cli(account,['quota','--format','json'],root/'quota-after.local.json')
    assert q.returncode==0
    quota=next(x for x in json.loads(q.stdout) if x['resource']=='GPU')
    remaining=float(quota['remaining'].removesuffix('h'))
    used=0 if phase=='cpu' else round(entry['gpu_hours_before']-remaining,4)
    t=now()
    with edit_claims() as doc:
        c=next(c for c in doc['claims'] if c['account']==account and c['job']==job and c['session']=='R')
        assert c['status'] in ('running','done')
        c.update(status='done',completed_at=t,gpu_hours_actual=used,quota_hours_remaining=remaining,note=f'{phase.upper()} smoke COMPLETE; verified output; '+('T4x2 and Internet OK.' if phase=='gpu' else 'Python version recorded; no model loaded.'))
        if phase=='cpu':
            nextjob=f'v72-b-{account}-gpu-smoke-01'
            assert not any(c['account']==account and c['status'] in ('claimed','running','unavailable') for c in doc['claims'])
            assert not any(c['job']==nextjob for c in doc['claims'])
            doc['claims'].append(dict(account=account,session='B',job=nextjob,kernel_slug='',status='claimed',claimed_at=t,expected_end=(datetime.fromisoformat(t)+timedelta(minutes=20)).isoformat(),gpu_hours_estimate=5/60,note='Onboarding GPU smoke after CPU PASS; hard limit 300 seconds; no training.'))
    def update(s):
        j=next(j for j in s['kaggle_jobs'] if j['id']==job)
        j.update(results_verified=True,result_summary=result,results=str(root/'results'),gpu_hours_actual=used,quota_hours_remaining=remaining,verified_at=t)
        s.setdefault('account_onboarding',{}).setdefault('results',{}).setdefault(account,{})[phase]={'job':job,'status':'PASS','verified_at':t,'gpu_hours_remaining':remaining}
        return s
    update_state('outputs/train-state.json',update)
    print(json.dumps(dict(account=account,phase=phase,result='PASS',gpu_hours_actual=used,gpu_hours_remaining=remaining)),flush=True)

if __name__=='__main__':collect(sys.argv[1],sys.argv[2])
