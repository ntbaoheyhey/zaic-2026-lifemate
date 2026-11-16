import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

from autopilot_state import atomic_write, now, update_state
from kaggle_claims import edit_claims

CLI = str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
ACCOUNTS = json.loads(Path('kaggle/accounts.local.json').read_text())
def cli(account, args, log):
    env = dict(os.environ, KAGGLE_API_TOKEN=(Path(ACCOUNTS[account]).expanduser()/'access_token').read_text().strip())
    result = subprocess.run([CLI,*args], env=env, capture_output=True, text=True, timeout=55)
    Path(log).write_text(result.stdout + result.stderr)
    return result

def push(account, phase):
    job=f'v72-b-{account}-{phase}-smoke-01'
    root=Path('outputs/kaggle')/job
    meta=json.loads((root/'kernel/kernel-metadata.json').read_text())
    report=json.loads((root/'preflight.json').read_text())
    assert meta['is_private'] is True
    assert report['notebook_sha256']==hashlib.sha256((root/'kernel/notebook.ipynb').read_bytes()).hexdigest()
    assert len(report['layouts'])==4 and all(r['passed'] for r in report['layouts'])
    t=now()
    with edit_claims() as doc:
        own=[c for c in doc['claims'] if c['account']==account and c['status'] in ('claimed','running')]
        assert len(own)==1 and own[0]['session']=='B' and own[0]['job']==job and own[0]['status']=='claimed'
        assert not any(c['account']==account and c['status']=='unavailable' for c in doc['claims'])
        r=cli(account,['kernels','list','--mine','--page-size','100','--format','json'],root/'inventory-before.local.log')
        assert r.returncode==0
        try: inventory=json.loads(r.stdout)
        except ValueError:
            assert r.stdout.strip() in ('No kernels found','No kernels found.','Not found','[]'), 'Unrecognized inventory; inspect privately'
            inventory=[]
        state=json.loads(Path('outputs/train-state.json').read_text())
        for item in inventory:
            matches=[j for j in state['kaggle_jobs'] if j.get('account')==account and j.get('slug')==item['ref'].split('/')[-1]]
            assert len(matches)==1 and matches[0]['status']=='COMPLETE' and matches[0].get('results_verified'), 'Inventory contains an unverified kernel'
            assert matches[0]['id'].startswith('v72-b-') and matches[0]['phase']=='cpu', 'Unexpected prior kernel'

        q=cli(account,['quota','--format','json'],root/'quota-before.local.json')
        assert q.returncode==0
        quota=next(x for x in json.loads(q.stdout) if x['resource']=='GPU')
        remaining=float(quota['remaining'].removesuffix('h'))
        assert remaining>=3+ (5/60 if phase=='gpu' else 0)
        own[0].update(expected_end=(datetime.fromisoformat(t)+timedelta(minutes=20)).isoformat(),inventory_checked_at=t,gpu_hours_before=remaining)
    args=['kernels','push','-p',str(root/'kernel'),'-t','300' if phase=='gpu' else '120']
    if phase=='gpu':args+=['--accelerator','NvidiaTeslaT4']
    r=cli(account,args,root/'push.local.log')
    success=r.returncode==0 and 'successfully pushed' in r.stdout.lower()
    with edit_claims() as doc:
        c=next(c for c in doc['claims'] if c['account']==account and c['job']==job and c['session']=='B')
        c.update(status='running' if success else 'failed',kernel_slug=meta['id'],push_exit=r.returncode,pushed_at=now())
        if not success:c['note']='Onboarding push failed; inspect private local log before retry.'
    def update(s):
        assert not any(j['id']==job for j in s['kaggle_jobs'])
        s['kaggle_jobs'].append(dict(id=job,account=account,slug=meta['id'].split('/')[-1],status='RUNNING' if success else 'ERROR',submitted_at=t,next_status_after=(datetime.fromisoformat(t)+timedelta(minutes=15)).isoformat(),gpu_budget_seconds=300 if phase=='gpu' else 0,preflight_layouts_passed=4,notebook_sha256=report['notebook_sha256'],phase=phase,share_required=True,gpu_hours_before=remaining))
        return s
    update_state('outputs/train-state.json',update)
    print(json.dumps(dict(account=account,job=job,push_exit=r.returncode,success=success,gpu_hours_before=remaining)),flush=True)

if __name__=='__main__': push(sys.argv[1],sys.argv[2])
