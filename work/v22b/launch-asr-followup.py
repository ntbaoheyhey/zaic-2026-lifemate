"""Launch a fixed-epoch B4/B5 follow-up only after the recorded ASR decision."""
import base64
import copy
import datetime
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', 'outputs/kaggle/group-sharing-20261105-01']
from kaggle_claims import edit_claims
from share_records import metadata, principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest

account, jobid = sys.argv[1:]
assert account in ('acc15','acc16','acc17','acc18','acc19','acc20') and jobid.startswith('v22b-asr-')
job = Path('.worktrees/ship/kaggle/jobs') / jobid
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

pre=load(job/'preflight.json')
assert pre['authorization']=='USER-APPROVED v22-B' and pre['training'] is True
from v22_asr_followup import validate
mode, recipe = pre['mode'], pre['recipe']
validate(recipe, mode, pre['hard_wall_seconds'])
assert jobid.startswith('v22b-asr-' + mode + '-')
assert pre['public_or_private_test_used_for_training'] is False
assert pre['public_or_private_test_included'] is (mode == 'final')
assert pre['new_local_weights'] is False
assert pre['physical_gpu_hour_cap'] == pre['hard_wall_seconds'] * 2 / 3600
assert pre['estimate_hours'] == pre['hard_wall_seconds'] / 3600
bus = Path('outputs/handoff/v22')
assert any(p.exists() and sha(p) == recipe['decision_sha256'] for p in (bus/'B3.done', bus/'B2.done'))
assert not (bus / ('B4.done' if mode == 'crossfit' else 'B5.done')).exists()

assert sha(job/'kernel/notebook.ipynb')==pre['notebook_sha256']
assert not (root/'push-attempt.json').exists(), 'Reconcile existing push'
assert not any(c['job']==jobid for c in load('outputs/handoff/kaggle-claims.json')['claims'])
assert 'OK' in Path('outputs/handoff/v22/prelaunch-unittest.log').read_text()[-200:]
assert 'All checks passed!' in Path('outputs/handoff/v22/prelaunch-ruff.log').read_text()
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
dataset=pre['source_dataset']
with api.build_kaggle_client() as client:
    assert metadata(client, {'kind':'datasets', 'ref':dataset})['isPrivate']
if mode == 'final' and recipe['candidate'] == 'Q-X':
    kernels = [load('outputs/kaggle/group-sharing-20261105-01/records/acc5/kernels-notebook-zaic26-v7-b-asr2-epoch-01.json')['ref']]
    with api.build_kaggle_client() as client:
        assert metadata(client, {'kind':'kernels', 'ref':kernels[0]})['isPrivate']
    files,cursor=api.kernels_output(kernels[0]+'/1',str(source_read/'asr2'),file_pattern=r'^asr-lora-result/run[.]json$',quiet=True,force=False,page_size=100)
    assert not cursor and files

api.dataset_download_file(dataset,'asr-source-receipt.json',path=source_read,quiet=True,unzip=True)
assert sha(source_read/'asr-source-receipt.json')==pre['source_sha256']
datasets=[dataset]
if mode == 'final':
    extra=owner+'/'+jobid+'-sanity'
    inputs=job/'input'
    (inputs/'dataset-metadata.json').write_text(json.dumps({'id':extra,'title':'ZAIC '+jobid+' public inference sanity and pinned metadata','licenses':[{'name':'other'}]})+'\n')
    if (root/'dataset-create.json').exists():
        created=load(root/'dataset-create.json')
        assert created['status']=='Ok'
    else:
        assert not (root/'dataset-attempt.json').exists(), 'Reconcile final sanity upload'
        save('dataset-attempt.json',{'time':now().isoformat()})
        created=api.dataset_create_new(str(inputs),public=False,quiet=True,convert_to_csv=False).to_dict()
        save('dataset-create.json',created)
        assert not created.get('error')
    for attempt in range(36):
        try:ready=json.loads(api.dataset_status(extra,format='json'))['status']=='ready'
        except Exception as error:
            if getattr(getattr(error,'response',None),'status_code',None)!=403:raise
            ready=False
        if ready:break
        time.sleep(2)
    else:raise RuntimeError('Final sanity upload pending; reconcile without re-upload')
    share('datasets',extra)
    listing=api.dataset_list_files(extra,page_size=100).to_dict()
    assert not listing.get('nextPageToken')
    save('inference-input-list.json',listing)
    datasets.append(extra)
save('source-access.json',{'private':True,'actual_worker_read':True,'source_receipts_read':True,'mode':mode,'model_source':'public-pinned-HF' if not kernels else 'private-pinned-ASR2'})
meta={'id':owner+'/notebook-zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':datasets,'competition_sources':[],'kernel_sources':kernels}
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')

with edit_claims(handoff='outputs/handoff/v22/B-NOW.md') as doc:
    assert not any(c['account']==account and c['status'] in {'running','claimed','unavailable'} for c in doc['claims'])
    assert not any(c['job']==jobid for c in doc['claims'])
    limit=4 if now().isoformat() < '2026-11-14T07:00:00+07:00' else 3
    assert sum(c.get('session')=='V22B' and c['status'] in {'claimed','running'} for c in doc['claims']) < limit
    assert sum(c.get('physical_gpu_hours_actual',c.get('physical_gpu_hour_cap',0)) for c in doc['claims'] if c.get('session')=='V22B' and c['job'].startswith('v22b-asr-'+mode+'-')) + pre['physical_gpu_hour_cap'] <= (10 if mode=='crossfit' else 4)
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
                existing=metadata(client,{'kind':'kernels','ref':kernel.ref})
            if status=='NO_SAVED_SESSION_404' and existing.get('currentVersionNumber') is None:
                last_run=datetime.datetime.fromisoformat(existing['lastRunTime'].replace('Z','+00:00'))
                assert last_run < now()-datetime.timedelta(days=1)
                assert q.time_reserved.total_seconds()==0
                row['preserved_unsaved_notebook']=True
            else:
                assert existing['enableGpu'] is False
                row['preserved_cpu_only']=True
        inventory.append(row)
    save('inventory.json',{'time':now().isoformat(),'remaining_hours':remaining,'quota':q.to_dict(),'kernels':inventory})
    claim={'account':account,'session':'V22B','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(seconds=pre['hard_wall_seconds'])).isoformat(),'gpu_hours_estimate':pre['estimate_hours'],'physical_gpu_hour_cap':pre['physical_gpu_hour_cap'],'quota_at_claim':remaining,'authorization':'USER-APPROVED v22-B','attempt':int(jobid.rsplit('-',1)[-1]),'mode':mode,'recipe':recipe,'note':'B4/B5 '+mode+' fixed-epoch '+recipe['candidate']+';one GPU/process;private original-train ASR text/audio;public20 only after final training;no task labels/final states.'}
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
with edit_claims(handoff='outputs/handoff/v22/B-NOW.md') as doc:
    entry=next(c for c in doc['claims'] if c['job']==jobid)
    entry.update(status='running',kernel_slug=actual,submitted_at=now().isoformat(),notebook_version=1,next_status_after=(now()+datetime.timedelta(minutes=15)).isoformat())
share('kernels',actual)
with api.build_kaggle_client() as client:
    m=metadata(client,{'kind':'kernels','ref':actual})
    save('attachment.private.json',m)
    assert m['isPrivate'] and m['enableGpu'] and len(m.get('datasetDataSources',[]))==len(datasets)
    assert len(m.get('kernelDataSources',[]))==len(kernels)
save('privacy.json',{'verified_private':True,'group_editor_verified':True,'actual_input_read_verified':True,'source_count':len(kernels)})
print(json.dumps({'job':jobid,'account':account,'submitted':True,'private_shared':True,'cap_hours':pre['estimate_hours'],'quota_before':remaining}),flush=True)
