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
assert (account,jobid) in {('acc9','v21-c2-seg03'),('acc14','v21-r1-seg03'),('acc10','v21-c3-seg04')}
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
assert pre['authorization']=='USER-APPROVED v21'
assert sha(job/'kernel/notebook.ipynb')==pre['notebook_sha256']
assert sha(job/'plan.local.json')==pre['plan_sha256']
assert load(job/'cpu-preflight.json')['passed']
assert not load(job/'cpu-preflight.json').get('full_suite_pending')
from v20_g0_worker import validate_budget
validate_budget(plan)
from v21_training import recipe
config=json.loads(base64.b64decode(plan['files']['bundle/config.json']))
recipe(config,[json.loads(r) for r in base64.b64decode(plan['files']['bundle/messages.jsonl']).splitlines()])
assert pre['required_quota_hours']==pre['estimate_hours']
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
    parent=plan['parent_job']
    assert parent==spec['job']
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
if plan.get('initiative')=='V21' and not plan.get('continuation') and not plan.get('probe_recovery'):
    spec=config['warm_start_spec']
    assert spec['job'] in {'v20-i13-lr-b-01','v20-f1-b-01','v20-i18-seg01'}
    ref=load('kaggle/jobs/'+spec['job']+'/kernel/kernel-metadata.json')['id']
    assert str(api.kernels_status(ref).status).split('.')[-1]=='COMPLETE'
    with api.build_kaggle_client() as client:
        assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
    files,cursor=api.kernels_output(ref+'/1',str(source_read/'warm-start'),file_pattern='^'+__import__('re').escape(spec['adapter_directory']+'/adapter_config.json')+'$',quiet=True,force=False,page_size=100)
    assert not cursor and any(sha(p)==spec['adapter_sha256']['adapter_config.json'] for p in files)
    kernels.append(ref)
if plan.get('probe_recovery'):
    spec=plan['probe_recovery']['checkpoint']
    assert spec['job'] in {'v21-c2-seg02-r02','v21-r1-seg02','v21-c3-seg03'}
    assert plan['probe_recovery']['all_panels_unstarted'] is True
    assert plan['training'] is False and plan['training_seconds']==0
    transfer_root=Path('work/v21')/(spec['job']+'-probe-transfer')
    transfer=load(transfer_root/'transfer.json')
    assert transfer['parent_job']==spec['job']
    assert transfer['private'] and transfer['group_editor_verified'] and not transfer['local_weight_file_written']
    ref=load(transfer_root/'dataset-attempt.private.json')['ref']
    with api.build_kaggle_client() as client:
        assert metadata(client,{'kind':'datasets','ref':ref})['isPrivate']
    listing=api.dataset_list_files(ref,page_size=100).to_dict()
    save('checkpoint-files.private.json',listing)
    assert not listing.get('nextPageToken')
    listed=listing.get('files',listing.get('datasetFiles',[]))
    names=[row.get('name',row.get('fileName')) for row in listed]
    matches=[name for name in names if name and Path(name).name=='adapter_config.json']
    assert len(matches)==1
    name=matches[0]
    target=source_read/'probe-parent';target.mkdir(exist_ok=True)
    api.dataset_download_file(ref,name,path=target,quiet=True,unzip=True)
    candidates=list(target.rglob('adapter_config.json'))
    assert len(candidates)==1 and sha(candidates[0])==spec['adapter_sha256']['adapter_config.json']
    assert {r['file']:r['sha256'] for r in transfer['files']}[spec['checkpoint_record']]==spec['checkpoint_record_sha256']
    checkpoint_datasets.append(ref)
if plan.get('continuation'):
    parent=plan['continuation']['parent_job']
    transfer_root=Path('work/v21')/(parent+'-checkpoint-transfer')
    transfer=load(transfer_root/'transfer.json')
    assert transfer['parent_job']==parent and len(transfer['files'])==9
    assert transfer['private'] and transfer['group_editor_verified'] and not transfer['local_weight_file_written']
    assert transfer['next_position']==plan['continuation']['next_position']
    pins={r['file']:r['sha256'] for r in transfer['files']}
    assert pins['fit/resume-receipt.json']==plan['continuation']['receipt_sha256']
    assert 'fit/optimizer.pt' in pins
    ref=load(transfer_root/'dataset-attempt.private.json')['ref']
    with api.build_kaggle_client() as client:
        assert metadata(client,{'kind':'datasets','ref':ref})['isPrivate']
    listing=api.dataset_list_files(ref,page_size=100).to_dict()
    save('checkpoint-files.private.json',listing)
    assert not listing.get('nextPageToken')
    listed=listing.get('files',listing.get('datasetFiles',[]))
    names=[row.get('name',row.get('fileName')) for row in listed]
    assert set(Path(n).name for n in names)==set(Path(n).name for n in pins)
    receipt_name=next(n for n in names if Path(n).name=='resume-receipt.json')
    target=source_read/'parent';target.mkdir(exist_ok=True)
    api.dataset_download_file(ref,receipt_name,path=target,quiet=True,unzip=True)
    files=list(target.rglob('resume-receipt.json'))
    assert len(files)==1 and sha(files[0])==plan['continuation']['receipt_sha256']
    saved=load(files[0])
    assert {'fit/'+k:v for k,v in saved['files_sha256'].items()}.items() <= pins.items()
    checkpoint_datasets.append(ref)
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
assert not listing.get('nextPageToken')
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
                info=metadata(client,{'kind':'kernels','ref':kernel.ref})
            unsaved=(status=='NO_SAVED_SESSION_404' and info['currentVersionNumber'] is None)
            assert info['enableGpu'] is False or (unsaved and q.time_reserved.total_seconds()==0)
            row['preserved_cpu_only']=info['enableGpu'] is False
            row['preserved_unsaved_draft']=unsaved
        inventory.append(row)
    save('inventory.json',{'time':now().isoformat(),'remaining_hours':remaining,'quota':q.to_dict(),'kernels':inventory})
    claim={'account':account,'session':'V21','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(seconds=pre['hard_wall_seconds'])).isoformat(),'gpu_hours_estimate':pre['estimate_hours'],'quota_at_claim':remaining,'authorization':'USER-APPROVED v21','attempt':1,'note':pre.get('arm','AUDIO_STARTUP')+';one GPU/process;240-source probe selection;local scoring;no evaluation labels/final states.'}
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
