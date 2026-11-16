import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import now, atomic_write
from kaggle_claims import edit_claims

JOB = sys.argv[1]
ROOT = Path('outputs/kaggle') / JOB
CLI = str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
ACCOUNTS = json.loads(Path('kaggle/accounts.local.json').read_text())
META = json.loads((ROOT/'kernel/kernel-metadata.json').read_text())
RUN = json.loads((ROOT/'run.json').read_text())
ESTIMATE = float(RUN.get('gpu_hours_estimate', 3.0 if 'a152' in JOB else 1.0))
assert RUN['status'] == 'PREPARED-NOT-PUSHED' and not RUN.get('submitted_at')
assert json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused'] is False
TERMINAL = {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}
OBSERVED = {}
STAMP = dt.datetime.now().strftime('%H%M%S')

def call(account, args, tag):
    credential = Path(ACCOUNTS[account]).expanduser()
    env = dict(os.environ, KAGGLE_CONFIG_DIR=str(credential), KAGGLE_API_TOKEN=(credential/'access_token').read_text().strip())
    r = subprocess.run([CLI, *args], env=env, capture_output=True, text=True, timeout=60)
    result = {'at': now(), 'exit': r.returncode, 'stdout': r.stdout, 'stderr': r.stderr}
    p = ROOT/(account+'-'+STAMP+'-'+tag+'.local.json')
    p.write_text(json.dumps(result, indent=2)+'\n'); p.chmod(0o600)
    return result

def remember(account, slug, status, stamp):
    if account and slug and status and stamp:
        key = (account, slug.rsplit('/', 1)[-1])
        if key not in OBSERVED or stamp > OBSERVED[key][1]:
            OBSERVED[key] = (str(status).upper(), stamp)

def walk(value):
    if isinstance(value, list):
        for row in value: walk(row)
    elif isinstance(value, dict):
        slug = value.get('slug') or value.get('kernel_slug') or value.get('kernel') or value.get('ref')
        if not slug and value.get('account') and value.get('id'):
            slug = 'notebook-zaic26-'+value['id']
        if isinstance(slug, str):
            remember(value.get('account'), slug, value.get('last_remote_status') or value.get('status'), value.get('last_status_at') or value.get('last_verified_at') or value.get('checked_at'))
        for row in value.values(): walk(row)

for name in ['autopilot', 'train', 'deploy', 'cuda']:
    p = Path('outputs/'+name+'-state.json')
    if p.exists(): walk(json.loads(p.read_text()))
for p in Path('outputs/kaggle').glob('v8-p-*/selected-account*.local.json'):
    walk(json.loads(p.read_text()))

with edit_claims(handoff='research/lifemate/HANDOFF.md') as document:
    claims = document['claims']; walk(claims)
    own = [c for c in claims if c.get('session')=='P' and c.get('job')==JOB and c.get('status') in {'claimed','running'}]
    if own:
        assert len(own)==1 and own[0]['account']=='acc8' and own[0]['status']=='claimed', 'Existing active claim must be reconciled, not duplicated'
        inv = call('acc8', ['kernels','list','--mine','--page-size','200','--sort-by','dateRun','--format','json'], 'release-inventory')
        assert inv['exit']==0
        items=json.loads(inv['stdout']); assert len(items)<200
        assert not any(JOB in row['ref'] for row in items), 'Exact job already exists; do not push again'
        own[0].update(status='released', released_at=now(), note='No kernel exists for this job; acc8 cannot read the private FLA dataset or ASR source (HTTP403). GPU remains available for other authorized sources.')
    assert not any(c.get('job')==JOB and c.get('status') in {'claimed','running','done'} for c in claims)
    busy={c['account'] for c in claims if c.get('status') in {'claimed','running','unavailable'}}
    assert len({c['account'] for c in claims if c.get('session')=='P' and c.get('status') in {'claimed','running'}})<3
    ranked=[]
    for account in sorted(set(ACCOUNTS)-busy-{'acc8'}):
        q=call(account, ['quota','--format','json'], 'quota')
        if q['exit']: continue
        remaining=float(next(v['remaining'] for v in json.loads(q['stdout']) if v['resource']=='GPU').rstrip('h'))
        if remaining>=ESTIMATE+3: ranked.append((remaining,account))
    selected=None;checks=[]
    for remaining,account in sorted(ranked, reverse=True):
        inv=call(account, ['kernels','list','--mine','--page-size','200','--sort-by','dateRun','--format','json'], 'inventory')
        if inv['exit']:continue
        items=json.loads(inv['stdout']);assert len(items)<200
        assert not any(JOB in row['ref'] for row in items), 'Exact job exists; reconcile before retry'
        idle=True
        for item in items:
            if not item.get('lastRunTime'):continue
            started=dt.datetime.fromisoformat(item['lastRunTime'].replace('Z','+00:00'))
            if started.tzinfo is None:started=started.replace(tzinfo=dt.timezone.utc)
            if (dt.datetime.now().astimezone()-started).total_seconds()>13*3600:continue
            slug=item['ref'].rsplit('/',1)[-1];prior=OBSERVED.get((account,slug))
            if prior and dt.datetime.fromisoformat(prior[1])>=started and (prior[0] in TERMINAL or (dt.datetime.now().astimezone()-dt.datetime.fromisoformat(prior[1])).total_seconds()<600):
                status,at=prior
            else:
                check=call(account, ['kernels','status',item['ref']], 'status-'+slug)
                match=re.search(r'KernelWorkerStatus\.([A-Z_]+)',check['stdout'])
                status=match.group(1) if check['exit']==0 and match else 'UNKNOWN';at=check['at']
            checks.append({'account':account,'slug':slug,'status':status,'checked_at':at})
            if status not in TERMINAL:
                idle=False
                if status in {'RUNNING','QUEUED'}:
                    claims.append({'account':account,'session':'unknown','job':slug,'kernel_slug':item['ref'],'status':'running','claimed_at':now(),'expected_end':(started+dt.timedelta(hours=12)).isoformat(),'gpu_hours_estimate':12,'note':'P inventory found an unclaimed active kernel; preserve it.'})
        if not idle or not items:continue
        access=[]
        if 'flaconv' in JOB or RUN.get('dataset_reused_from'):
            for index, dataset in enumerate(META.get('dataset_sources', [])):
                access.append(call(account,['datasets','files',dataset,'--page-size','200','--format','json'],'dataset-access-'+str(index))['exit']==0)
        for kernel in META.get('kernel_sources',[]):
            access.append(call(account,['kernels','files',kernel,'--page-size','200','--format','json'],'asr-access')['exit']==0)
        if not all(access):continue
        owner=items[0]['ref'].split('/')[0]
        claim={'account':account,'session':'P','job':JOB,'kernel_slug':owner+'/notebook-zaic26-'+JOB,'status':'claimed','claimed_at':now(),'expected_end':(dt.datetime.now().astimezone()+dt.timedelta(hours=ESTIMATE+0.2)).isoformat(timespec='seconds'),'gpu_hours_estimate':ESTIMATE,'quota_remaining_at_claim':remaining,'note':'v8 P: highest fresh eligible quota with verified private source access; source and runtime remain frozen.'}
        claims.append(claim)
        selected={'account':account,'owner':owner,'quota_remaining':remaining,'claimed_at':claim['claimed_at'],'checks':checks,'eligible_quotas':ranked,'private_sources_readable':True,'acc8_excluded':'Private ASR source and FLA dataset HTTP403; no GPU restriction.'}
        path=ROOT/'selected-account-ready.local.json';atomic_write(path,selected);path.chmod(0o600)
        break
    print(json.dumps({'job':JOB,'selected_account':selected['account'] if selected else None,'quota':selected['quota_remaining'] if selected else None,'estimate':ESTIMATE,'checks':len(checks)}),flush=True)
if not selected:raise SystemExit('No eligible readable account; no notebook pushed')
