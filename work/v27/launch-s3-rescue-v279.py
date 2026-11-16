"""Launch one prechecked S3 notebook once under fresh complete locked admission."""
import argparse
import ast
import copy
import hashlib
import json
import shutil
import sys
from datetime import datetime,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/p) for p in ('scripts','src','outputs/handoff/v22/A/g1/operations-source-v1','outputs/kaggle/group-sharing-20261105-01')]
from kaggle_claims import edit_claims,live_admission
from lifemate.run_io import atomic_json
from share_records import metadata,principals
from v25_collect import authenticate
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
now=lambda:datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('job')
args=parser.parse_args()
bus=root/'outputs/handoff/v22'
assert args.job in {'v27b-s3-p50-p0-03','v27b-s3-p30-p1-03','v27b-s3-notebook-p0-03'}
work=root/'outputs/release/v27-s3/qualification-rescue-v279'
original=root/'outputs/release/v27-s3/qualification-preparation-v278'
receipt=load(work/'receipt.json')
item=next(r for r in receipt['jobs'] if r['job']==args.job)
job,account=item['job'],item['account']
assert account in {'acc4','acc12'} and account in load(bus/'LANES.json')['lanes']['A']['accounts']
freeze=load(bus/'D2B.json')['controller_freeze']
assert freeze['code_frozen'] and freeze['status']=='FROZEN' and freeze['C2_verdict']=='GO'
assert now()>=datetime.fromisoformat('2026-11-15T21:00:00+07:00')
assert freeze['commit']==receipt['controller_commit']
vk2=load(bus/'C/v27C-VK2-source.json')
assert vk2['verdict']=='GO'
source=load(original/'source/release.json')
for name,pin in vk2['source_sha256'].items():
    if not name.startswith('tests/'):
        assert source['source_sha256']['package/'+name]==pin
review=load(bus/'C/v27C-S3-rescue-plans-v279.json')
assert review['verdict']=='GO' and sha(work/'receipt.json')==review['preparation_receipt_sha256']
assert sha(original/'source/release.json')==review['source_release_sha256']
checked=next(r for r in review['jobs'] if r['job']==job)
for key,suffix in [('plan_sha256','.plan.json'),('notebook_sha256','.ipynb')]:
    assert sha(work/(job+suffix))==checked[key]==item[key]
plan=load(work/(job+'.plan.json'))
assert plan['D_controller_freeze_required'] and plan['source_commit']==receipt['source_commit']
access=load(root/'work/v27/s3-rescue-access-v279/complete.json')
assert access['status']=='TWO_ACCOUNTS_EXACT_INPUT_READS_VERIFIED'
assert access['preparation_receipt_sha256']==sha(original/'receipt.json')==receipt['original_preparation_sha256']
assert shutil.disk_usage(root).free>=80*2**30
launch=root/'outputs/kaggle'/job/'launch'
assert not (launch/'push-attempt.json').exists(), 'Never duplicate an attempted push'
kernel=launch/'kernel'
kernel.mkdir(parents=True,exist_ok=True)
shutil.copy2(work/(job+'.ipynb'),kernel/'notebook.ipynb')
shutil.copy2(work/(job+'.plan.json'),launch/'plan.local.json')
api=authenticate(root,account)
with api.build_kaggle_client() as client:
    req=IntrospectTokenRequest();req.token=client.api_token
    identity=client.security.oauth_client.introspect_token(req)
    assert identity.active
    owner=identity.username
    for kind,refs in [('datasets',receipt['datasets']),('kernels',receipt['kernels'])]:
        for ref in refs:
            detail=metadata(client,{'kind':kind,'ref':ref})
            assert detail['isPrivate'] and detail['currentVersionNumber']==1
meta={'id':owner+'/zaic26-'+job,'title':'ZAIC26 '+job,
    'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook',
    'is_private':True,'enable_gpu':True,'enable_internet':True,
    'dataset_sources':receipt['datasets'],'kernel_sources':receipt['kernels'],'competition_sources':[]}
atomic_json(kernel/'kernel-metadata.json',meta)
with edit_claims(root/'outputs/handoff/kaggle-claims.json',timeout=30,handoff=str(bus/'V27-NOW.md')) as doc:
    assert not any(c['job']==job for c in doc['claims'])
    evidence=live_admission(api,metadata,doc,'V27',account,item['wall_cap_hours'],
        next_deadline='2026-11-16T04:00:00+07:00',new_kernel=meta['id'],
        concurrency_path=root/'outputs/handoff/kaggle-concurrency.json')
    active = [c for c in doc['claims'] if c['job'] in evidence['inventory_gpu_jobs']]
    assert all(c['account'] == account and c['session'] == 'V27' for c in active)
    physical_reserved = sum(c.get('physical_gpu_hour_cap', 2 * c['gpu_hours_estimate']) for c in active)
    required = physical_reserved + plan['physical_gpu_hour_cap'] + 1.0
    assert evidence['gpu_hours_remaining'] >= required
    evidence['physical_gpu_hours_required_with_reserve'] = required
    evidence['existing_full_physical_caps_reserved'] = physical_reserved
    stamp=now()
    claim={'job':job,'session':'V27','account':account,'kernel_slug':meta['id'],'status':'claimed',
        'claimed_at':stamp.isoformat(),'expected_end':(stamp+timedelta(seconds=plan['hard_wall_seconds'])).isoformat(),
        'physical_gpu_hour_cap':plan['physical_gpu_hour_cap'],'gpu_hours_estimate':item['wall_cap_hours'],'quota_at_claim':evidence['gpu_hours_remaining'],
        'quota_shared':bool(evidence['inventory_gpu_jobs']),'concurrent_job_ids':evidence['inventory_gpu_jobs'],
        'authorization':'USER-APPROVED v27.9 bounded S3 queue rescue with unchanged inference','attempt':3,
        'finish_by':'2026-11-16T04:00:00+07:00'}
    doc['claims'].append(claim)
    atomic_json(launch/'inventory.json',evidence);atomic_json(launch/'claim.json',claim)
atomic_json(launch/'push-attempt.json',{'time':now().isoformat(),'notebook_sha256':item['notebook_sha256']})
result=api.kernels_push(str(kernel),timeout=str(plan['hard_wall_seconds']),acc='NvidiaTeslaT4').to_dict()
atomic_json(launch/'push-result.json',result)
binding_ok=result.get('versionNumber')==1 and result.get('ref','').removeprefix('/code/')==meta['id'] and not any(result.get(k) for k in ('error','invalidDatasetSources','invalidKernelSources'))
with edit_claims(root/'outputs/handoff/kaggle-claims.json',timeout=30,handoff=str(bus/'V27-NOW.md')) as doc:
    current=next(c for c in doc['claims'] if c['job']==job)
    current.update(notebook_version=result.get('versionNumber'),push_binding_GO=binding_ok)
    if binding_ok:
        current.update(status='running',submitted_at=now().isoformat(),
            next_status_after=(now()+timedelta(minutes=15)).isoformat())
assert binding_ok, 'Existing push requires reconciliation; never retry blindly'
helper=root/'.worktrees/ship/work/v24b/kaggle_common.py'
node=next(n for n in ast.parse(helper.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='share')
exec(compile(ast.Module(body=[node],type_ignores=[]),str(helper),'exec'))
share(api,owner,'kernels',meta['id'],launch/'privacy.json')
with api.build_kaggle_client() as client:
    detail=metadata(client,{'kind':'kernels','ref':meta['id']})
assert detail['isPrivate'] and detail['enableGpu'] and detail['currentVersionNumber']==1
assert set(detail['datasetDataSources'])==set(meta['dataset_sources'])
assert set(detail['kernelDataSources'])==set(meta['kernel_sources'])
atomic_json(launch/'remote-metadata-v1.json',detail)
print(json.dumps({'job':job,'account':account,'submitted':True,
    'cap_hours':item['wall_cap_hours'],'private_group_shared':True}),flush=True)
