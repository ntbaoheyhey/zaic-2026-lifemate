"""Launch one authorized A3 public shard with one frozen ASR per pair."""
import base64
import argparse
import copy
import datetime
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path[:0] = ['.worktrees/train/scripts', '.worktrees/train/src', 'work/v22', 'outputs/kaggle/group-sharing-20261105-01']
sys.path.insert(0, 'work/v23a')
from checkpoint_source import transfer_for, verify_dataset
from kaggle_claims import edit_claims, live_admission
from friday_public_asr import resolve
from share_records import metadata, principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('account')
parser.add_argument('jobid')
parser.add_argument('--deadline', help='ISO lane deadline, required for a second GPU session')
parser.add_argument('--prepare-only', action='store_true', help='Upload and verify private inputs without claiming or launching a GPU')
args = parser.parse_args()
account, jobid = args.account, args.jobid
public_manifest=json.loads(Path('outputs/handoff/v22/v24A-public-inputs.json').read_text())
selected_record=next(r for arm in public_manifest['arms'].values() for r in arm['shards'] if r['job']==jobid and r['account']==account)
a3_plan=json.loads(Path('outputs/handoff/v22/v24A-public-plan.json').read_text())
assert selected_record['source_job'] in {row['job'] for row in a3_plan['jobs']} | {row['job'] for row in a3_plan['soup']['parent_jobs']}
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
assert public and plan['authorization']=='USER-APPROVED v22-A'
pair_record=next(r for r in public_manifest['arms'].values() if any(s['job']==jobid for s in r['shards']))
selected_asr=resolve({'asr_final':pair_record['asr_selected_record']}) if pair_record.get('asr_selected_record') else resolve()
assert account!='acc13'
b=load('outputs/handoff/v22/B2A.json')
released={r if isinstance(r,str) else r['account'] for r in b.get('released_to_A',[])}
reserved=set(load('outputs/handoff/v22/A2B.json').get('v22_2',{}).get('B_account_plan_after_reset',['acc18','acc19','acc20']))-released
assert account not in reserved and account not in {'acc18','acc19','acc20'}
assert account in a3_plan['eval_pool']
assert pair_record['memory_fix_commit'].startswith('4166941f')
assert account not in {r['account'] for r in load('outputs/handoff/v22/A2C.json').get('released_to_C',[])}
selected_spec=json.loads(base64.b64decode(plan['files']['spec.json']))
selected_reference=json.loads(base64.b64decode(plan['files']['reference.json']))
assert selected_reference['asr_name']==selected_asr['name'] and selected_reference['asr_kind']==selected_asr['kind']
assert selected_spec['asr_sha256']==selected_asr['pins'] and selected_record['asr_source']==selected_asr['source']
live_asr=resolve()
pair_jobs={row['job'] for row in pair_record['shards']}
pair_started=any(c['job'] in pair_jobs for c in load('outputs/handoff/kaggle-claims.json')['claims'])
if not pair_started:
    assert live_asr['pins']==selected_asr['pins'] and live_asr['source']==selected_asr['source'], 'Refresh unstarted public pair from current B2A.asr_final'
if public:
    from v208_public_worker import validate_plan
else:
    from v208_g1_eval_worker import validate_plan
    assert plan['authorization']=='USER-APPROVED v22-A'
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
import runpy
api.upload_complete=runpy.run_path('work/v23a/chunked-upload.py')['upload_complete']
api.MAX_UPLOAD_RESUME_ATTEMPTS=3
with api.build_kaggle_client() as client:
    req=IntrospectTokenRequest();req.token=client.api_token
    identity=client.security.oauth_client.introspect_token(req)
    assert identity.active
    owner=identity.username
def share(kind,ref):
 with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
  m=metadata(c,{'kind':kind,'ref':ref});assert m['isPrivate']
  req=GetIamPolicyRequest.from_dict({'resourceId':{'type':'KAGGLE_RESOURCE_TYPE_'+kind.upper(),'id':m['id']}})
  before=c.security.iam_client.get_iam_policy(req).to_dict();assert before['owner']['user']['avatar']['userName']==owner
  bindings=copy.deepcopy(before.get('bindings',[]));editor=next((b for b in bindings if b['role']=='CANONICAL_ROLE_EDITOR'),None)
  if editor is None:editor={'role':'CANONICAL_ROLE_EDITOR','members':[]};bindings.append(editor)
  if not any(x.get('group',{}).get('id')==5572999 for x in editor.get('members',[])):
   editor.setdefault('members',[]).append({'group':{'id':5572999}})
   c.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId':req.to_dict()['resourceId'],'policy':{'bindings':bindings}}))
  after=c.security.iam_client.get_iam_policy(req).to_dict();aftermeta=metadata(c,{'kind':kind,'ref':ref})
  assert principals(before)<=principals(after) and before['owner']==after['owner'] and aftermeta['isPrivate']
  assert any(x.get('group',{}).get('id')==5572999 for b in after['bindings'] if b['role']=='CANONICAL_ROLE_EDITOR' for x in b.get('members',[]))
  with KaggleClient(api_token=(Path(mapping['acc1']).expanduser()/'access_token').read_text().strip()) as gc:
   gp=gc.security.iam_client.get_iam_policy(req).to_dict()
   assert any(x.get('group',{}).get('avatar',{}).get('name')=='Zalo AI Challenge 2026' for b in gp['bindings'] for x in b.get('members',[]) if x.get('group',{}).get('id')==5572999)
  save('sharing-'+kind+'.json',{'ref':ref,'private':True,'verified':True,'before':before,'after':after})

kernels=[]
checkpoint_datasets=[]
source_read=root/'source-read';source_read.mkdir(exist_ok=True)
if plan.get('startup_only') or plan.get('audio_only') or (plan.get('training') is False and 'spec.json' in plan['files']):
    spec=json.loads(base64.b64decode(plan['files']['spec.json']))
    parent_specs=[spec]
    assert spec['job']==selected_record['source_job']
    if 'soup' in spec:
        from v23_soup import second_spec
        second=second_spec(spec)
        assert second['job']==selected_record['soup_parent']['job']
        assert second['adapter_directory']==f"checkpoints/{selected_record['soup_parent']['checkpoint']}/adapter"
        parent_specs.append(second)
    assert len(parent_specs)==(2 if selected_record.get('soup_parent') else 1)
    for i,parent_spec in enumerate(parent_specs):
        parent=parent_spec['job']
        parent_claim=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==parent)
        assert parent_claim['session'] in {'V22A','V23A','V24A'}
        checkpoint=Path(parent_spec['adapter_directory']).parent.name
        transport=transfer_for(parent,checkpoint,inference=True)
        if transport:
            name='fit/'+parent_spec['adapter_directory']+'/adapter_config.json'
            ref=verify_dataset(api,transport,source_read/f'checkpoint-dataset-{i}',name,parent_spec['adapter_sha256']['adapter_config.json'],metadata)
            if ref not in checkpoint_datasets:checkpoint_datasets.append(ref)
            continue
        assert parent_claim['last_remote_status']=='COMPLETE', 'Failed kernel requires verified dataset transport'
        ref=parent_claim['kernel_slug']
        with api.build_kaggle_client() as client:
            assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
        pattern='^fit/'+__import__('re').escape(parent_spec['adapter_directory']+'/adapter_config.json')+'$'
        files,cursor=api.kernels_output(ref+'/'+str(parent_claim['notebook_version']),str(source_read/f'checkpoint-{i}'),file_pattern=pattern,quiet=True,force=False,page_size=100)
        assert not cursor and any(sha(p)==parent_spec['adapter_sha256']['adapter_config.json'] for p in files)
        if ref not in kernels:kernels.append(ref)
    asr_source=selected_asr['source']
    if 'dataset' in asr_source:
        ref=asr_source['dataset']
        with api.build_kaggle_client() as client:
            asr_meta=metadata(client,{'kind':'datasets','ref':ref})
            assert asr_meta['isPrivate'] and asr_meta['currentVersionNumber']==asr_source['version']==1
        asr_read=source_read/'asr';asr_read.mkdir(exist_ok=True)
        api.dataset_download_file(ref,asr_source['evidence_file'],path=asr_read,quiet=True,unzip=True)
        assert any(sha(p)==asr_source['evidence_sha256'] for p in asr_read.rglob(asr_source['evidence_file']) if p.is_file())
        if ref not in checkpoint_datasets:checkpoint_datasets.append(ref)
    else:
        ref=asr_source['kernel']
        with api.build_kaggle_client() as client:
            assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
        files,cursor=api.kernels_output(ref+'/'+str(asr_source['version']),str(source_read/'asr'),file_pattern=asr_source['evidence_pattern'],quiet=True,force=False,page_size=100)
        assert not cursor and files
        pin=asr_source['evidence_sha256']
        assert any(sha(p)==pin for p in files) if pin else any(Path(p).name=='run.json' for p in files)
        if ref not in kernels:kernels.append(ref)
if plan.get('continuation'):
    parent=plan['continuation']['parent_job']
    ref=load('kaggle/jobs/'+parent+'/kernel/kernel-metadata.json')['id']
    with api.build_kaggle_client() as client:
        assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
    files,cursor=api.kernels_output(ref+'/1',str(source_read/'parent'),file_pattern=r'^fit/resume-receipt[.]json$',quiet=True,force=False,page_size=100)
    assert not cursor and any(sha(p)==plan['continuation']['receipt_sha256'] for p in files)
    kernels.append(ref)
dataset=owner+'/'+jobid+'-input'
assert 6 <= len(dataset.split('/')[1]) <= 50
(job/'input/dataset-metadata.json').write_text(json.dumps({'id':dataset,'title':('ZAIC '+jobid+' private input')[:50],'licenses':[{'name':'other'}]})+'\n')
if (root/'dataset-create.json').exists():
    created=load(root/'dataset-create.json')
    assert created['status']=='Ok' and created['ref'].removeprefix('/datasets/')==dataset
else:
    if (root/'dataset-attempt.json').exists():
        save('dataset-resume.json',{'time':now().isoformat(),'reason':'Resume the same private dataset id and SDK upload state after an unbounded transport stall; no GPU push occurred.'})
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
worker_name=pre.get('worker_file','public-worker.py' if public else 'fit-worker.py')
listing=api.dataset_list_files(dataset,page_size=100).to_dict()
save('input-files.private.json',listing)
if not public: assert not listing.get('nextPageToken')
api.dataset_download_file(dataset,worker_name,path=source_read,quiet=True,unzip=True)
assert sha(source_read/worker_name)==pre['worker_sha256']
save('source-access.json',{'private':True,'actual_worker_read':True,'source_receipts_read':True,'model_source':'public-pinned-HF'})
meta={'id':owner+'/notebook-zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':[dataset]+checkpoint_datasets,'competition_sources':[],'kernel_sources':kernels}
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')

if args.prepare_only:
    save('kernel-ready.json', {'time':now().isoformat(),'job':jobid,'account':account,'private':True,'group_shared':True,'source_access_verified':True,'asr':selected_asr['name'],'plan_sha256':pre['plan_sha256'],'gpu_jobs_launched':0})
    print(json.dumps({'job':jobid,'account':account,'status':'KERNEL_PREPARED','gpu_jobs_launched':0}),flush=True)
    raise SystemExit(0)

lines=Path('outputs/handoff/v22/A-NOW.md').read_text().splitlines();lines[-2]='INTENT: '+account+' '+jobid+' public634 on two T4s; parent '+selected_record['source_job']+' '+selected_record['checkpoint']+';50s '+selected_asr['name']+';claim before push.';lines[-1]='Updated '+now().isoformat();Path('outputs/handoff/v22/A-NOW.md').write_text('\n'.join(lines)+'\n')
with edit_claims(handoff='outputs/handoff/v22/A-NOW.md') as doc:
    if selected_record.get('launch_before'):
        assert now()+datetime.timedelta(minutes=5) <= datetime.datetime.fromisoformat(selected_record['launch_before']), 'Public run must end before the account release cutoff'
    assert not any(c['job']==jobid for c in doc['claims'])
    observation=live_admission(api,metadata,doc,'V24A',account,pre['estimate_hours'],
                               next_deadline=args.deadline,new_kernel=meta['id'])
    remaining=observation['gpu_hours_remaining']
    for current in doc['claims']:
        if current.get('job') in observation['inventory_gpu_jobs']:
            current['quota_shared']=True
    save('inventory.json',observation)
    claim={'account':account,'session':'V24A','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(seconds=pre['hard_wall_seconds'])).isoformat(),'gpu_hours_estimate':pre['estimate_hours'],'quota_at_claim':remaining,'authorization':'USER-APPROVED v24-A V1','attempt':selected_record.get('attempt',1),'note':pre.get('arm','AUDIO_STARTUP')+';GPU0 p0/GPU1 p1;one GPU/process;v25 final public;50s watchdog;'+selected_asr['name']+' batched;inference only;no evaluation labels/final states.'}
    claim['quota_shared']=bool(observation['inventory_gpu_jobs'])
    claim['concurrent_job_ids']=observation['inventory_gpu_jobs']
    doc['claims'].append(claim)
    save('claim.json',claim)
for name in ('plan.local.json','preflight.json','cpu-preflight.json'):
    (root/name).write_bytes((job/name).read_bytes())
save('push-attempt.json',{'time':now().isoformat()})
result=api.kernels_push(str(job/'kernel'),timeout=str(pre['hard_wall_seconds']),acc='NvidiaTeslaT4').to_dict()
save('push-result.json',result)
assert result['versionNumber']==1
assert not result.get('invalidDatasetSources') and not result.get('invalidKernelSources') and not result.get('error')
actual=result['ref'].removeprefix('/code/')
assert actual.split('/')[0]==owner
meta['id']=actual
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
with edit_claims(handoff='outputs/handoff/v22/A-NOW.md') as doc:
    entry=next(c for c in doc['claims'] if c['job']==jobid)
    entry.update(status='running',kernel_slug=actual,submitted_at=now().isoformat(),notebook_version=1,next_status_after=(now()+datetime.timedelta(minutes=15)).isoformat())
share('kernels',actual)
with api.build_kaggle_client() as client:
    m=metadata(client,{'kind':'kernels','ref':actual})
    save('attachment.private.json',m)
    assert m['isPrivate'] and m['enableGpu'] and set(m.get('datasetDataSources',[]))==set(meta['dataset_sources'])
    assert len(m.get('kernelDataSources',[]))==len(kernels)
save('privacy.json',{'verified_private':True,'group_editor_verified':True,'actual_input_read_verified':True,'source_count':len(kernels)})
print(json.dumps({'job':jobid,'account':account,'submitted':True,'private_shared':True,'cap_hours':pre['estimate_hours'],'quota_before':remaining}),flush=True)
