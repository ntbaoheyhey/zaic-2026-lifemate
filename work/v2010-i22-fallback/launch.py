"""Launch a sealed v20.10 segment or startup probe, never repeat a push."""
import base64
import copy
import datetime
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path[:0] = ['src', 'scripts', 'outputs/kaggle/group-sharing-20261105-01']
from kaggle_claims import edit_claims
from share_records import metadata, principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest

account, jobid = sys.argv[1:]
assert (account,jobid) in {('acc15','v20-i22-public-p0'),('acc16','v20-i22-public-p1')}
verdict_path=Path('outputs/handoff/v20/i22-heldout-01-verdict/report.json')
if not verdict_path.exists():
    raise ValueError('I22 public waits for the actual complete held-out verdict')
verdict=json.loads(verdict_path.read_text())
assert verdict['status']=='I22_FAIL' and verdict['public_candidate'] is False
assert verdict['g1_pass'] is False and verdict['g3_recipe_eligible'] is False
job = Path('kaggle/jobs') / jobid
root = Path('outputs/kaggle') / jobid / 'launch'
root.mkdir(parents=True, exist_ok=True)
root.chmod(0o700)
load = lambda p: json.loads(Path(p).read_text())
now = lambda: datetime.datetime.now().astimezone()
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(name, data):
    p=root/name
    p.write_text(json.dumps(data,indent=2,default=str)+'\n')
    p.chmod(0o600)

pre,plan=load(job/'preflight.json'),load(job/'plan.local.json')
assert plan['authorization']=='USER-APPROVED v20.8'
assert plan['mode']=='public-audio' and plan['training'] is False and plan['samples']==317
assert plan['index']==int(jobid[-1]) and pre['worker_file']=='public-worker.py'
from v208_public_worker import validate_plan
validate_plan(plan)
reference=json.loads(base64.b64decode(plan['files']['reference.json']))
spec=json.loads(base64.b64decode(plan['files']['spec.json']))
from v208_public import FALLBACK_POLICY, require_public_fallback
assert reference['fallback_public']==FALLBACK_POLICY and reference['s2_disaster_pending'] is True
require_public_fallback(reference['quality'],spec)
assert reference['quality_report_sha256']==sha(verdict_path)
assert reference['spec_sha256']==verdict['spec_sha256']
assert hashlib.sha256(base64.b64decode(plan['files']['spec.json'])).hexdigest()==verdict['spec_sha256']
assert plan['input_archive_sha256']==sha(job/'input/public-input.tar.gz')
assert sha(job/'kernel/notebook.ipynb')==pre['notebook_sha256']
assert sha(job/'plan.local.json')==pre['plan_sha256']
assert load(job/'cpu-preflight.json')['passed']
assert not (root/'push-attempt.json').exists(), 'Reconcile the existing push; never repeat it'
assert not any(c['job']==jobid for c in load('outputs/handoff/kaggle-claims.json')['claims'])
mapping=load('kaggle/accounts.local.json')
folder=Path(mapping[account]).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(folder)
os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
with api.build_kaggle_client() as client:
    req=IntrospectTokenRequest();req.token=client.api_token
    identity=client.security.oauth_client.introspect_token(req)
    assert identity.active
    owner=identity.username
helper=Path('work/v208-i08/launch.py').read_text()
start=helper.index('def share(kind,ref):')
end=helper.index("\nwith KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:",start)
exec(helper[start:end],globals())
kernels=[]
source_read=root/'source-read';source_read.mkdir(exist_ok=True)
if plan.get('startup_only') or plan.get('audio_only') or (plan.get('training') is False and 'spec.json' in plan['files']):
    spec=json.loads(base64.b64decode(plan['files']['spec.json']))
    parent=spec['job']
    assert parent=='v20-i18-seg01'
    kernels=[load('kaggle/jobs/'+parent+'/kernel/kernel-metadata.json')['id']]
    kernels+=load('kaggle/jobs/v20-g1-b-02/kernel/kernel-metadata.json')['kernel_sources']
    for i,ref in enumerate(kernels):
        with api.build_kaggle_client() as client:
            assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
        pattern='^'+__import__('re').escape(spec['adapter_directory']+'/adapter_config.json')+'$' if i==0 else r'^asr-lora-result/run[.]json$'
        files,cursor=api.kernels_output(ref+'/1',str(source_read/str(i)),file_pattern=pattern,quiet=True,force=False,page_size=100)
        assert not cursor and files
        if i==0:
            assert any(sha(p)==spec['adapter_sha256']['adapter_config.json'] for p in files)
        else:
            assert any(Path(p).name=='run.json' for p in files)
if plan.get('continuation'):
    parent=plan['continuation']['parent_job']
    ref=load('kaggle/jobs/'+parent+'/kernel/kernel-metadata.json')['id']
    with api.build_kaggle_client() as client:
        assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
    files,cursor=api.kernels_output(ref+'/1',str(source_read/'parent'),file_pattern=r'^fit/resume-receipt[.]json$',quiet=True,force=False,page_size=100)
    assert not cursor and any(sha(p)==plan['continuation']['receipt_sha256'] for p in files)
    kernels.append(ref)
dataset=owner+'/'+jobid+'-input'
(job/'input/dataset-metadata.json').write_text(json.dumps({'id':dataset,'title':'ZAIC '+jobid+' private input','licenses':[{'name':'other'}]})+'\n')
dataset_existed = (root/'dataset-attempt.json').exists()
if dataset_existed:
    created=load(root/'dataset-create.json')
    assert created['status']=='Ok' and created['ref'].removeprefix('/datasets/')==dataset
else:
    save('dataset-attempt.json',{'time':now().isoformat()})
    created=api.dataset_create_new(str(job/'input'),public=False,quiet=True,convert_to_csv=False).to_dict()
    save('dataset-create.json',created)
    assert not created.get('error')
if dataset_existed and (job/'mount-refresh.json').exists():
    if not (root/'dataset-mount-version-attempt.json').exists():
        save('dataset-mount-version-attempt.json', {'time':now().isoformat(),'plan_sha256':sha(job/'plan.local.json')})
        versioned=api.dataset_create_version(str(job/'input'),version_notes='Preserve public input bytes; support the expanded mount with manifest pins.',quiet=True,convert_to_csv=False,delete_old_versions=False).to_dict()
        save('dataset-mount-version.json',versioned)
        assert not versioned.get('error')
    else:
        versioned=load(root/'dataset-mount-version.json')
        assert not versioned.get('error')
for attempt in range(36):
    try:
        ready=json.loads(api.dataset_status(dataset,format='json'))['status']=='ready'
    except Exception as error:
        if getattr(getattr(error,'response',None),'status_code',None)!=403:
            raise
        ready=False
    if ready:
        break
    time.sleep(2)
else:
    raise RuntimeError('Private dataset pending; preserve and reconcile it')
share('datasets',dataset)
worker_name=pre.get('worker_file','fit-worker.py')
pages=[]
cursor=None
while True:
    listing=api.dataset_list_files(dataset,page_token=cursor,page_size=100).to_dict()
    pages.append(listing)
    cursor=listing.get('nextPageToken')
    if not cursor:break
save('input-files-mount-fixed.private.json',{'pages':pages})
worker_read=source_read/'mount-fixed';worker_read.mkdir(exist_ok=True)
api.dataset_download_file(dataset,worker_name,path=worker_read,quiet=True,unzip=True,force=True)
assert sha(worker_read/worker_name)==pre['worker_sha256']
save('source-access.json',{'private':True,'actual_worker_read':True,'source_receipts_read':True,'model_source':'public-pinned-HF'})
meta={'id':owner+'/notebook-zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':[dataset],'competition_sources':[],'kernel_sources':kernels}
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')

with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
    assert not any(c['account']==account and c['status'] in {'running','claimed','unavailable'} for c in doc['claims'])
    assert not any(c['job']==jobid for c in doc['claims'])
    q=api.quota_view().gpu_quota
    remaining=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600
    required=pre.get('required_quota_hours',pre['estimate_hours'])
    assert remaining>=required and q.time_reserved.total_seconds()==0
    inventory=[]
    for kernel in api.kernels_list(mine=True,page_size=100,sort_by='dateRun'):
        if not kernel.ref:
            info=json.loads(kernel.to_json())
            assert info.get('lastRunTime','').startswith('2010-04-01')
            continue
        try:
            status=str(api.kernels_status(kernel.ref).status).split('.')[-1]
        except Exception as error:
            if getattr(getattr(error,'response',None),'status_code',None)!=404:
                raise
            status='NO_SAVED_SESSION_404'
        row={'ref':kernel.ref,'status':status}
        if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
            with api.build_kaggle_client() as client:
                assert metadata(client,{'kind':'kernels','ref':kernel.ref})['enableGpu'] is False
            row['preserved_cpu_only']=True
        inventory.append(row)
    save('inventory.json',{'time':now().isoformat(),'remaining_hours':remaining,'quota':q.to_dict(),'kernels':inventory})
    claim={'account':account,'session':'V20','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(seconds=pre['hard_wall_seconds'])).isoformat(),'gpu_hours_estimate':pre['estimate_hours'],'quota_at_claim':remaining,'authorization':'USER-APPROVED v20.10','attempt':1,'note':'I22 explicit public fallback;I22_FAIL/I18_STOP/G3_ineligible preserved;one GPU/process;no training or evaluation labels/final states.'}
    doc['claims'].append(claim)
    save('claim.json',claim)
save('push-attempt.json',{'time':now().isoformat()})
result=api.kernels_push(str(job/'kernel'),timeout=str(pre['hard_wall_seconds']),acc='NvidiaTeslaT4').to_dict()
save('push-result.json',result)
assert result['versionNumber']==1
assert not result.get('invalidDatasetSources') and not result.get('invalidKernelSources') and not result.get('error')
actual=result['ref'].removeprefix('/code/')
assert actual.split('/')[0]==owner
meta['id']=actual
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
    entry=next(c for c in doc['claims'] if c['job']==jobid)
    entry.update(status='running',kernel_slug=actual,submitted_at=now().isoformat(),notebook_version=1,next_status_after=(now()+datetime.timedelta(minutes=15)).isoformat())
share('kernels',actual)
with api.build_kaggle_client() as client:
    m=metadata(client,{'kind':'kernels','ref':actual})
    save('attachment.private.json',m)
    assert m['isPrivate'] and m['enableGpu'] and len(m.get('datasetDataSources',[]))==1
    assert len(m.get('kernelDataSources',[]))==len(kernels)
save('privacy.json',{'verified_private':True,'group_editor_verified':True,'actual_input_read_verified':True,'source_count':len(kernels)})
print(json.dumps({'job':jobid,'account':account,'submitted':True,'private_shared':True,'cap_hours':pre['estimate_hours'],'quota_before':remaining}),flush=True)
