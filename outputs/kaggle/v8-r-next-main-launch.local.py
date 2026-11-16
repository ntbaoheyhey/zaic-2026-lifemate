import concurrent.futures
import importlib.util
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from autopilot_state import atomic_write, now, update_state
from check_training_jobs import parse_status
from kaggle_claims import edit_claims
from kaggle_preflight import preflight

JOB, STAGE = sys.argv[1:3]
MODES = {
    'v8-r-main-merge-fp16-02': ('main-merge-full', 3600, 'v8-r-main-merge-s1-01'),
    'v8-r-main-common48-01': ('main-common-full', 3600, 'v8-r-main-common-s2-01'),
}
assert JOB in MODES
PHASE, BUDGET, REQUIRED_SMOKE = MODES[JOB]
state = json.loads(Path('outputs/train-state.json').read_text())
main = next(j for j in state['kaggle_jobs'] if j['id'] == 'v7-b-main-resume-01')
assert main['status'] == 'COMPLETE' and main.get('selected_checkpoint_collection', {}).get('completed_epoch')
if REQUIRED_SMOKE:
    smoke = next(j for j in state['kaggle_jobs'] if j['id'] == REQUIRED_SMOKE)
    assert smoke['status'] == 'COMPLETE' and smoke.get('results_verified')
    smoke_run = json.loads((Path(smoke['results']) / 'run.json').read_text())
    assert smoke_run['status'] == ('complete' if 'common48' in JOB else 'smoke-complete')
    if 'common48' in JOB: assert smoke_run['smoke'] and smoke_run['examples'] == 2
ROOT = Path('outputs/kaggle') / JOB
REPORT = ROOT / ('audit-' + now()[11:19].replace(':',''))
REPORT.mkdir()
spec = importlib.util.spec_from_file_location('local_cli', 'outputs/kaggle/v72-b-onboard.local.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
def call(account, args, tag):
    return m.cli(account,args,REPORT/(account+'-'+tag+'.local.log'))
def quota(account):
    r=call(account,['quota','--format','json'],'quota')
    if r.returncode:return account,None
    gpu=next(x for x in json.loads(r.stdout) if x['resource']=='GPU')
    return account,float(gpu['remaining'].removesuffix('h'))
assert json.loads(Path('outputs/train-state.json').read_text())['user_paused'] is False
if STAGE == 'claim':
    report=preflight(ROOT/'kernel/notebook.ipynb',ROOT/'upload')
    atomic_write(ROOT/'preflight.json',report)
    with edit_claims(timeout=55) as doc:
        assert not any(c['job']==JOB for c in doc['claims']), 'Existing claim: resume the right stage, never duplicate'
        assert len({c['account'] for c in doc['claims'] if c['session']=='R' and c['status'] in ('claimed','running')})<4
        blocked={c['account'] for c in doc['claims'] if c['status'] in ('claimed','running','unavailable')}
        available=sorted(set(m.ACCOUNTS)-blocked)
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            quotas=dict(pool.map(quota,available))
        candidates=sorted([a for a,v in quotas.items() if v is not None and v>=BUDGET/3600+3],key=lambda a:(-quotas[a],a))
        chosen=None
        state=json.loads(Path('outputs/train-state.json').read_text())
        for account in candidates:
            verified=account in {'acc1','acc2','acc3','acc4','acc5'} or state.get('account_onboarding',{}).get('results',{}).get(account,{}).get('gpu',{}).get('status')=='PASS'
            if not verified:continue
            r=call(account,['kernels','list','--mine','--page-size','200','--sort-by','dateRun','--format','json'],'inventory')
            if r.returncode:continue
            items=json.loads(r.stdout)
            if not items:continue
            idle=True
            for i,item in enumerate(items):
                claims=[c for c in doc['claims'] if c.get('kernel_slug')==item['ref'] and c['status'] in ('done','failed','released')]
                terminal_time=max([c.get('completed_at',c.get('released_at','')) or '' for c in claims],default='')
                run_time=item.get('lastRunTime')
                if terminal_time and run_time:
                    remote=datetime.fromisoformat(run_time.replace('Z','+00:00'))
                    if remote.tzinfo is None:
                        from datetime import timezone
                        remote=remote.replace(tzinfo=timezone.utc)
                    if remote<=datetime.fromisoformat(terminal_time):continue
                response=call(account,['kernels','status',item['ref']],f'status-{i}')
                if response.returncode:idle=False;break
                status=parse_status(response.stdout)
                if status not in ('COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'):
                    idle=False
                    doc['claims'].append(dict(account=account,session='unknown',job=item['ref'].split('/')[-1],kernel_slug=item['ref'],status='running',claimed_at=now(),expected_end=(datetime.fromisoformat(now())+timedelta(hours=12)).isoformat(),note='Observed active kernel without live claim during R inventory; do not overwrite.'))
                    break
            if idle:
                chosen=(account,items[0]['ref'].split('/')[0]);break
        assert chosen,'No eligible account; no push'
        account,owner=chosen; stamp=now()
        doc['claims'].append(dict(account=account,session='R',job=JOB,kernel_slug=owner+'/notebook-zaic26-'+JOB,status='claimed',claimed_at=stamp,expected_end=(datetime.fromisoformat(stamp)+timedelta(seconds=BUDGET+600)).isoformat(),gpu_hours_estimate=BUDGET/3600,gpu_hours_before=quotas[account],note='v8 R0 main selected-checkpoint export; highest eligible quota plus3h reserve; private, preflight4 PASS; full export requires verified smoke.'))
    for filename,target in [('kernel-metadata.json',ROOT/'kernel/kernel-metadata.json'),('dataset-metadata.json',ROOT/'upload/dataset-metadata.json')]:
        metadata=json.loads((Path('kaggle/jobs')/JOB/filename).read_text().replace('<KAGGLE_OWNER>',owner))
        atomic_write(target,metadata)
    def change(s):
        assert not any(j['id']==JOB for j in s['kaggle_jobs'])
        s['kaggle_jobs'].append(dict(id=JOB,account=account,slug='notebook-zaic26-'+JOB,status='PREPARED-NOT-PUSHED',gpu_hours_before=quotas[account],gpu_budget_seconds=BUDGET,preflight=str(ROOT/'preflight.json'),phase=PHASE,session='R',private=True,claimed_at=stamp))
        return s
    update_state('outputs/train-state.json',change)
    print(json.dumps({'job':JOB,'account':account,'status':'claimed','quota':quotas[account]}),flush=True)
elif STAGE == 'upload':
    claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
    claim=next(c for c in claims if c['session']=='R' and c['job']==JOB)
    assert claim['status']=='claimed'
    account=claim['account']
    # A create is attempted once. On uncertainty, reconcile dataset status before retry.
    marker=ROOT/'dataset-create-attempted.json'
    assert not marker.exists(),'Dataset create already attempted; reconcile exact dataset'
    atomic_write(marker,{'at':now(),'account':account})
    r=call(account,['datasets','create','-p',str(ROOT/'upload'),'-r','skip'],'dataset-create')
    print(json.dumps({'job':JOB,'account':account,'dataset_create_exit':r.returncode}),flush=True)
elif STAGE == 'push':
    with edit_claims(timeout=55) as doc:
        claim=next(c for c in doc['claims'] if c['session']=='R' and c['job']==JOB)
        assert claim['status']=='claimed'
        account=claim['account']
        assert not any(c['account']==account and c['job']!=JOB and c['status'] in ('claimed','running','unavailable') for c in doc['claims'])
    metadata=json.loads((ROOT/'kernel/kernel-metadata.json').read_text())
    assert metadata['is_private'] is True
    dataset=json.loads((ROOT/'upload/dataset-metadata.json').read_text())['id']
    r=call(account,['datasets','status',dataset,'--format','json'],'dataset-status')
    assert r.returncode==0 and json.loads(r.stdout)['status'].lower()=='ready','Dataset not ready; claim retained'
    marker=ROOT/'kernel-push-attempted.json'
    assert not marker.exists(),'Push already attempted: reconcile exact kernel before any retry'
    atomic_write(marker,{'at':now(),'account':account})
    r=call(account,['kernels','push','-p',str(ROOT/'kernel'),'--accelerator','NvidiaTeslaT4','-t',str(BUDGET)],'kernel-push')
    assert r.returncode==0 and 'successfully pushed' in r.stdout.lower(),'Unclear push; retain claim and reconcile'
    stamp=now()
    with edit_claims(timeout=55) as doc:
        c=next(c for c in doc['claims'] if c['session']=='R' and c['job']==JOB)
        c.update(status='running',submitted_at=stamp,expected_end=(datetime.fromisoformat(stamp)+timedelta(seconds=BUDGET+600)).isoformat())
    def change(s):
        j=next(j for j in s['kaggle_jobs'] if j['id']==JOB)
        j.update(status='RUNNING',submitted_at=stamp,next_status_after=(datetime.fromisoformat(stamp)+timedelta(minutes=15)).isoformat())
        s.setdefault('share_actions',[]).append(dict(account=account,job=JOB,kernel_url='https://www.kaggle.com/code/'+metadata['id'],dataset_url='https://www.kaggle.com/datasets/'+dataset,action='Open Share, add Zalo AI Challenge 2026 with view permission; keep private.',created_at=stamp))
        return s
    update_state('outputs/train-state.json',change)
    print(json.dumps({'job':JOB,'account':account,'status':'RUNNING','private':True,'budget_seconds':BUDGET}),flush=True)
else:raise ValueError('Unknown stage')
