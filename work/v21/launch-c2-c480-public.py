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

sys.path[:0] = ['scripts', 'outputs/kaggle/group-sharing-20261105-01']
from kaggle_claims import edit_claims
from share_records import metadata, principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest

account, jobid = sys.argv[1:]
assert (account,jobid) in {('acc5','v21-c2-c480-public-p0-01'),('acc16','v21-c2-c480-public-p1-01')}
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
public=plan.get('mode')=='public-audio'
if public:
    from v208_public_worker import validate_plan
else:
    from v208_g1_eval_worker import validate_plan
    assert plan['authorization']=='USER-APPROVED v21'
validate_plan(plan)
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
checkpoint_datasets=[]
source_read=root/'source-read';source_read.mkdir(exist_ok=True)
if plan.get('startup_only') or plan.get('audio_only') or (plan.get('training') is False and 'spec.json' in plan['files']):
    spec=json.loads(base64.b64decode(plan['files']['spec.json']))
    parent=spec['job']
    assert parent=='v21-c2-seg02-r02'; assert public or plan['parent_job']==parent
    transfer_root=Path('work/v21')/(parent+'-probe-transfer')
    transfer=load(transfer_root/'transfer.json')
    assert transfer['parent_job']==parent and len(transfer['files'])==8
    assert transfer['private'] and transfer['group_editor_verified'] and not transfer['local_weight_file_written']
    pins={r['file']:r['sha256'] for r in transfer['files']}
    assert pins[spec['checkpoint_record']]==spec['checkpoint_record_sha256']
    assert pins['input-provenance.json']==spec['training_provenance_sha256']
    assert all(pins[spec['adapter_directory']+'/'+name]==expected for name,expected in spec['adapter_sha256'].items())
    ref=load(transfer_root/'dataset-attempt.private.json')['ref']
    with api.build_kaggle_client() as client:
        assert metadata(client,{'kind':'datasets','ref':ref})['isPrivate']
    listing=api.dataset_list_files(ref,page_size=100).to_dict();save('checkpoint-files.private.json',listing)
    assert not listing.get('nextPageToken')
    listed=listing.get('files',listing.get('datasetFiles',[]))
    names=[row.get('name',row.get('fileName')) for row in listed]
    assert set(Path(n).name for n in names)==set(Path(n).name for n in pins)
    name=next(n for n in names if Path(n).name=='adapter_config.json')
    target=source_read/'checkpoint';target.mkdir(exist_ok=True)
    api.dataset_download_file(ref,name,path=target,quiet=True,unzip=True)
    configs=list(target.rglob('adapter_config.json'));assert len(configs)==1 and sha(configs[0])==spec['adapter_sha256']['adapter_config.json']
    checkpoint_datasets.append(ref)
    kernels=load('kaggle/jobs/v20-g1-b-02/kernel/kernel-metadata.json')['kernel_sources']
    for i,ref in enumerate(kernels):
        with api.build_kaggle_client() as client:
            assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
        files,cursor=api.kernels_output(ref+'/1',str(source_read/str(i)),file_pattern=r'^asr-lora-result/run[.]json$',quiet=True,force=False,page_size=100)
        retained=list(Path('outputs/kaggle/v21-c2-selected-a152-01/launch/source-read/1').rglob('run.json'))
        assert len(retained)==1 and not cursor and any(Path(p).name=='run.json' and sha(p)==sha(retained[0]) for p in files)
        local_export=load('models/v7-b-asr2-fp16-01/run.json')
        assert spec['asr_sha256']==local_export['files_sha256']
        assert sha('models/v7-b-asr2-fp16-01/run.json')==spec['asr_manifest_sha256']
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
if (root/'dataset-attempt.json').exists():
    created=load(root/'dataset-create.json')
    assert created['status']=='Ok' and created['ref'].removeprefix('/datasets/')==dataset
else:
    save('dataset-attempt.json',{'time':now().isoformat()})
    created=api.dataset_create_new(str(job/'input'),public=False,quiet=True,convert_to_csv=False).to_dict()
    save('dataset-create.json',created)
    assert not created.get('error')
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
listing=api.dataset_list_files(dataset,page_size=100).to_dict()
save('input-files.private.json',listing)
if not public: assert not listing.get('nextPageToken')
api.dataset_download_file(dataset,worker_name,path=source_read,quiet=True,unzip=True)
assert sha(source_read/worker_name)==pre['worker_sha256']
save('source-access.json',{'private':True,'actual_worker_read':True,'source_receipts_read':True,'model_source':'public-pinned-HF'})
meta={'id':owner+'/notebook-zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':[dataset]+checkpoint_datasets,'competition_sources':[],'kernel_sources':kernels}
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')

with edit_claims(handoff='research/lifemate/V21-NOW.md') as doc:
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
    claim={'account':account,'session':'V21','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(seconds=pre['hard_wall_seconds'])).isoformat(),'gpu_hours_estimate':pre['estimate_hours'],'quota_at_claim':remaining,'authorization':'USER-APPROVED v21','attempt':1,'note':pre.get('arm','AUDIO_STARTUP')+';one GPU/process;v21 audio selection;local scoring;no evaluation labels/final states.'}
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
with edit_claims(handoff='research/lifemate/V21-NOW.md') as doc:
    entry=next(c for c in doc['claims'] if c['job']==jobid)
    entry.update(status='running',kernel_slug=actual,submitted_at=now().isoformat(),notebook_version=1,next_status_after=(now()+datetime.timedelta(minutes=15)).isoformat())
share('kernels',actual)
with api.build_kaggle_client() as client:
    m=metadata(client,{'kind':'kernels','ref':actual})
    save('attachment.private.json',m)
    assert m['isPrivate'] and m['enableGpu'] and len(m.get('datasetDataSources',[]))==1+len(checkpoint_datasets)
    assert len(m.get('kernelDataSources',[]))==len(kernels)
save('privacy.json',{'verified_private':True,'group_editor_verified':True,'actual_input_read_verified':True,'source_count':len(kernels),'checkpoint_dataset_count':len(checkpoint_datasets)})
print(json.dumps({'job':jobid,'account':account,'submitted':True,'private_shared':True,'cap_hours':pre['estimate_hours'],'quota_before':remaining}),flush=True)
