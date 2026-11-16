"""Launch one collected B3 ASR comparison within its shared three-GPU-hour cap."""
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

account, jobid, screen_job, *extra_screens = sys.argv[1:]
assert len(extra_screens) <= 1
assert account.startswith('acc') and jobid.startswith('v22b-asr-pair-')
assert screen_job.startswith('v22b-asr-') and '-pair-' not in screen_job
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

pre,plan=load(job/'preflight.json'),load(job/'plan.local.json')
public=False
assert plan['authorization']=='USER-APPROVED v22-B' and plan['mode']=='paired-asr-a152'
expected_panels={'candidate':152,'control':152}
if 'asr_second' in plan:expected_panels['second']=152
assert not plan['training'] and plan['panels']==expected_panels
assert bool(extra_screens)==('asr_second' in plan)
assert 1800 <= plan['hard_wall_seconds'] <= 5400
assert plan['physical_gpu_hour_cap']==plan['hard_wall_seconds']*2/3600
assert not plan['evaluation_labels_uploaded'] and not plan['final_states_uploaded']
assert not any(p.startswith(('scoring/','pools/')) for p in plan['files'])
assert sha(job/'kernel/notebook.ipynb')==pre['notebook_sha256']
assert sha(job/'plan.local.json')==pre['plan_sha256']
assert load(job/'cpu-preflight.json')['passed']
assert load(job/'cpu-preflight.json')['samples_per_arm']==152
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
spec=json.loads(base64.b64decode(plan['files']['spec.json'],validate=True))
handoff=load('outputs/handoff/v22/A2B.json')['provisional_llm']
assert handoff['job']==spec['job'] and handoff['adapter_sha256']==spec['adapter_sha256']
sources=[(screen_job,plan['asr_candidate'])]
if extra_screens:sources.append((extra_screens[0],plan['asr_second']))
control_ref=load('outputs/kaggle/group-sharing-20261105-01/records/acc5/kernels-notebook-zaic26-v7-b-asr2-epoch-01.json')['ref']
checks=[(handoff['kernel_slug'],'^'+__import__('re').escape(spec['adapter_directory']+'/adapter_config.json')+'$',spec['adapter_sha256']['adapter_config.json']),
        (control_ref,r'^asr-lora-result/run[.]json$',None)]
for source_job,selected in sources:
 source_claim=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==source_job)
 assert source_claim['session']=='V22B' and source_claim['status']=='done'
 assert load('outputs/kaggle/'+source_job+'/collected/collection.json')['remote_status'] in {'COMPLETE','ERROR'}
 checks.append((source_claim['kernel_slug'],'^asr-screen/'+__import__('re').escape(selected['name'])+'/best[.]json$',selected['best_receipt_sha256']))
kernels=list(dict.fromkeys(ref for ref,_,_ in checks))
for i,(ref,pattern,expected_hash) in enumerate(checks):
 with api.build_kaggle_client() as client:
  assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
 files,cursor=api.kernels_output(ref+'/1',str(source_read/str(i)),file_pattern=pattern,quiet=True,force=False,page_size=100)
 assert not cursor and files
 if expected_hash:assert any(sha(p)==expected_hash for p in files)
 else:assert any(Path(p).name=='run.json' for p in files)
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
worker_name='v22-worker.py'
listing=api.dataset_list_files(dataset,page_size=100).to_dict()
save('input-files.private.json',listing)
if not public: assert not listing.get('nextPageToken')
api.dataset_download_file(dataset,worker_name,path=source_read,quiet=True,unzip=True)
assert sha(source_read/worker_name)==pre['worker_sha256']
save('source-access.json',{'private':True,'actual_worker_read':True,'source_receipts_read':True,'model_source':'public-pinned-HF'})
meta={'id':owner+'/notebook-zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':[dataset],'competition_sources':[],'kernel_sources':kernels}
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')

with edit_claims(handoff='outputs/handoff/v22/B-NOW.md') as doc:
    assert not any(c['account']==account and c['status'] in {'running','claimed','unavailable'} for c in doc['claims'])
    assert not any(c['job']==jobid for c in doc['claims'])
    limit=4 if now().isoformat() < '2026-11-14T07:00:00+07:00' else 3
    assert sum(c.get('session')=='V22B' and c['status'] in {'claimed','running'} for c in doc['claims'])<limit
    spent=sum(c.get('physical_gpu_hours_actual',c.get('physical_gpu_hour_cap',0)) for c in doc['claims'] if c.get('session')=='V22B' and c['job'].startswith('v22b-asr-pair-'))
    assert spent + plan['physical_gpu_hour_cap'] <= 3.0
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
    claim={'account':account,'session':'V22B','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(seconds=pre['hard_wall_seconds'])).isoformat(),'gpu_hours_estimate':pre['estimate_hours'],'physical_gpu_hour_cap':plan['physical_gpu_hour_cap'],'quota_at_claim':remaining,'authorization':'USER-APPROVED v22-B','attempt':int(jobid.rsplit('-',1)[-1]),'note':'B3 paired A152; frozen LLM, batched candidate ASR and ASR2 control; 50s watchdog; local score at50 and zero samples over30; two processes/two GPUs; no labels/final states uploaded.'}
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
    assert m['isPrivate'] and m['enableGpu'] and len(m.get('datasetDataSources',[]))==1
    assert len(m.get('kernelDataSources',[]))==len(kernels)
save('privacy.json',{'verified_private':True,'group_editor_verified':True,'actual_input_read_verified':True,'source_count':len(kernels)})
print(json.dumps({'job':jobid,'account':account,'submitted':True,'private_shared':True,'cap_hours':pre['estimate_hours'],'quota_before':remaining}),flush=True)
