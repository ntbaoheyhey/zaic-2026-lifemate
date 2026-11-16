"""Prepare or push a sealed W2a arm with a matched first-checkpoint pilot."""
import argparse
import copy
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path[:0]=['.worktrees/train/scripts','.worktrees/train/src','work/v23a','work/v22','outputs/kaggle/group-sharing-20261105-01']
from checkpoint_source import transfer_for, verify_dataset
from kaggle_claims import edit_claims, live_admission
from friday_public_asr import resolve
from v24_wave_prepare import final_parent
from share_records import metadata, principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--deadline', help='ISO lane deadline, required for a second GPU session')
p.add_argument('mode',choices=['prepare','push'])
p.add_argument('account')
p.add_argument('arm',choices=['F4syn-c','F5-c','F4-c','F5-S50','F5syn-c'])
a=p.parse_args()
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
now=lambda:datetime.datetime.now().astimezone()
bus=Path('outputs/handoff/v22');manifest=load(bus/'v251A-W2a-duplicates.json')
record=manifest['arms'][a.arm]
jobid=record['job'];job=Path('kaggle/jobs')/jobid
root=Path('outputs/kaggle')/jobid/'launch';root.mkdir(parents=True,exist_ok=True);root.chmod(0o700)
def save(name,value):
    dest=root/name;dest.write_text(json.dumps(value,indent=2,default=str)+'\n');dest.chmod(0o600)
pre,plan=load(job/'preflight.json'),load(job/'plan.local.json')
assert plan['authorization']=='USER-APPROVED v24-A W2a' and plan['training'] and not plan['smoke']
assert 'pilot' not in plan and plan['config']['arm_name']==a.arm and plan['config']['watchdog_seconds']==50
assert 0 < plan['hard_wall_seconds'] <= 32400
assert plan['finish_by'] == record['calendar_deadline'] == pre['finish_by']
if a.deadline is not None:
    assert a.deadline == plan['finish_by']
a.deadline = plan['finish_by']
assert a.arm in {'F5-c','F5-S50'} and a.account==record['account']
assert record['duplicate_of'] in {'v24a-f5-c-01','v24a-f5-s50-01'} and record['duplicate_policy']=='v25.1'
if a.mode=='push':
    assert now()>=datetime.datetime.fromisoformat('2026-11-14T22:00:00+07:00')
    from v24_session_stop import Backend
    original_claim=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==record['duplicate_of'])
    original_mapping=load('kaggle/accounts.local.json')
    original_token=(Path(original_mapping[original_claim['account']]).expanduser()/'access_token').read_text().strip()
    with KaggleClient(api_token=original_token) as original_client:
        live_original=Backend(original_client).status(original_claim)
    if live_original!='QUEUED':
        print(json.dumps({'arm':a.arm,'status':'DUPLICATE_NOT_NEEDED','original_status':live_original}),flush=True)
        raise SystemExit(0)

assert a.account not in {'acc13','acc18','acc19','acc20'}
parent_path=Path('outputs/kaggle')/record['parent_job']/'launch/plan.local.json'
assert sha(parent_path)==record['parent_plan_sha256']
parent_plan=load(parent_path)
state,resume=final_parent(parent_plan,parent_path.parent.parent/'collected')
assert plan['resume']==resume==record['resume']
assert plan['config']['wave_pilot']['sources']==720
assert plan['config']['checkpoint_interval']==720
assert plan['config']['arm']['learning_rate']==parent_plan['config']['arm']['learning_rate']/2
assert plan['config']['pool_pins']=={**parent_plan['config']['pool_pins'],**({'SYNTH':plan['config']['pool_pins']['SYNTH']} if 'SYNTH' in plan['config']['pool_pins'] else {})}
assert plan['config']['evaluation_spec']==parent_plan['config']['evaluation_spec']
assert sha(job/'plan.local.json')==record['control_sha256']==pre['plan_sha256']
assert sha(job/'kernel/notebook.ipynb')==pre['notebook_sha256']
assert load(job/'cpu-preflight.json')['passed']
assert not (root/'push-attempt.json').exists(), 'Reconcile the existing attempt; never repeat'
assert not any(c['job']==jobid for c in load('outputs/handoff/kaggle-claims.json')['claims'])
assert record['status'] in ['PRIVATE_INPUTS_UPLOADED','KERNEL_PREPARED']
mapping=load('kaggle/accounts.local.json');folder=Path(mapping[a.account]).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
with api.build_kaggle_client() as client:
    req=IntrospectTokenRequest();req.token=client.api_token
    identity=client.security.oauth_client.introspect_token(req);assert identity.active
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
source_read=root/'source-read';source_read.mkdir(exist_ok=True)
spec=plan['init_spec'];claims=load('outputs/handoff/kaggle-claims.json')['claims']
kernels=[next(c['kernel_slug'] for c in claims if c['job']==spec['job'])]
selected_asr=resolve({'asr_for_eval':record['asr_selected_record']})
assert selected_asr['name']==plan['config']['asr_name'] and selected_asr['pins']==plan['config']['evaluation_spec']['asr_sha256']
asr_source=selected_asr['source']
assert asr_source['version'] == 1
for ref in kernels:
    with api.build_kaggle_client() as client:
        assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
    pattern='^'+re.escape(spec['adapter_directory']+'/adapter_config.json')+'$'
    files,cursor=api.kernels_output(ref+'/1',str(source_read/'initial'),file_pattern=pattern,quiet=True,force=False,page_size=100)
    assert not cursor and any(sha(p)==spec['adapter_sha256']['adapter_config.json'] for p in files)
asr_datasets=[]
if 'dataset' in asr_source:
    asr_ref=asr_source['dataset']
    with api.build_kaggle_client() as client:
        asr_meta=metadata(client,{'kind':'datasets','ref':asr_ref})
        assert asr_meta['isPrivate'] and asr_meta['currentVersionNumber']==asr_source['version']
    asr_read=source_read/'asr';asr_read.mkdir(exist_ok=True)
    api.dataset_download_file(asr_ref,asr_source['evidence_file'],path=asr_read,quiet=True,unzip=True)
    assert any(sha(p)==asr_source['evidence_sha256'] for p in asr_read.rglob(asr_source['evidence_file']) if p.is_file())
    asr_datasets.append(asr_ref)
else:
    asr_ref=asr_source['kernel']
    with api.build_kaggle_client() as client:
        assert metadata(client,{'kind':'kernels','ref':asr_ref})['isPrivate']
    files,cursor=api.kernels_output(asr_ref+'/'+str(asr_source['version']),str(source_read/'asr'),file_pattern=asr_source['evidence_pattern'],quiet=True,force=False,page_size=100)
    assert not cursor and any(sha(p)==asr_source['evidence_sha256'] for p in files)
    kernels.append(asr_ref)
checkpoint_datasets=[]
if plan.get('resume'):
    parent=next(c for c in claims if c['job']==plan['resume']['parent_job'])
    assert parent['session'] in {'V22A','V23A','V24A'} and parent['job']==record['parent_job']
    assert parent['status'] in {'done','failed'}
    transport=transfer_for(parent['job'])
    if transport:
        name='fit/checkpoints/'+transport['checkpoint']+'/resume-receipt.json'
        checkpoint_datasets=[verify_dataset(api,transport,source_read/'resume-dataset',name,plan['resume']['receipt_sha256'],metadata)]
        assert transport['next_position']==plan['resume']['next_position']
    else:
        assert parent['last_remote_status']=='COMPLETE', 'Failed parent requires verified dataset transport'
        parent_ref=parent['kernel_slug']
        with api.build_kaggle_client() as client:
            assert metadata(client,{'kind':'kernels','ref':parent_ref})['isPrivate']
        files,cursor=api.kernels_output(parent_ref+'/'+str(parent['notebook_version']),str(source_read/'resume'),file_pattern=r'^fit/checkpoints/[^/]+/resume-receipt[.]json$',quiet=True,force=False,page_size=100)
        assert not cursor and any(sha(p)==plan['resume']['receipt_sha256'] for p in files)
        kernels.append(parent_ref)
sources=list(dict.fromkeys(checkpoint_datasets+asr_datasets+record['dataset_sources']))
kernels=list(dict.fromkeys(kernels))
for ref in sources:
    with api.build_kaggle_client() as client:
        assert metadata(client,{'kind':'datasets','ref':ref})['isPrivate']
api.dataset_download_file(sources[-1],'v22-worker.py',path=source_read,quiet=True,unzip=True)
assert sha(source_read/'v22-worker.py')==pre['worker_sha256']
meta={'id':owner+'/zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':sources,'competition_sources':[],'kernel_sources':kernels}
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
save('kernel-ready.json',{'time':now().isoformat(),'account':a.account,'job':jobid,'private_inputs_readable':True,'actual_worker_read':True,'source_checkpoint_read':True,'notebook_sha256':pre['notebook_sha256'],'plan_sha256':pre['plan_sha256'],'model_weights_downloaded':False})
record.update(account=a.account,status='KERNEL_PREPARED',kernel_sources=kernels)
path=bus/'v251A-W2a-duplicates.json';tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(manifest,indent=2)+'\n');tmp.replace(path)
if a.mode=='prepare':
    print(json.dumps({'arm':a.arm,'account':a.account,'status':'KERNEL_PREPARED','gpu_jobs_launched':0}),flush=True)
    raise SystemExit(0)
lines=(bus/'A-NOW.md').read_text().splitlines()
lines[0]='v24-A active, replaces v23-A; v25 merged; preserve every running job.'
lines[-2]='NEXT: INTENDED '+a.account+' '+jobid+';W2a exact final parent;half LR;fresh cosine;720-source matched pilot;cap9h;claim before push.'
lines[-1]='Updated '+now().isoformat();(bus/'A-NOW.md').write_text('\n'.join(lines)+'\n')
with edit_claims(handoff=str(bus/'A-NOW.md')) as doc:
    assert not any(c['job']==jobid for c in doc['claims'])
    if record.get('calendar_deadline'):
        assert now()+datetime.timedelta(seconds=pre['hard_wall_seconds']) <= datetime.datetime.fromisoformat(record['calendar_deadline']), 'Refresh the unlaunched hard cap to preserve the calendar deadline'
    observation=live_admission(api,metadata,doc,'V24A',a.account,pre['estimate_hours'],
                               next_deadline=a.deadline,new_kernel=meta['id'])
    remaining=observation['gpu_hours_remaining']
    for current in doc['claims']:
        if current.get('job') in observation['inventory_gpu_jobs']:
            current['quota_shared']=True
    save('inventory.json',observation)
    claim={'account':a.account,'session':'V24A','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(seconds=pre['hard_wall_seconds'])).isoformat(),'gpu_hours_estimate':pre['estimate_hours'],'quota_at_claim':remaining,'authorization':'USER-APPROVED v24-A W2a','attempt':plan.get('retry',{}).get('attempt',1),'note':'v25.1 identical queued duplicate; MATCHED FIRST-CHECKPOINT PILOT '+a.arm+'; single GPU per process; GPU0 train/GPU1 eval; private pinned train pools; no test rows.'}
    claim['quota_shared']=bool(observation['inventory_gpu_jobs'])
    claim['finish_by']=plan['finish_by']
    claim['concurrent_job_ids']=observation['inventory_gpu_jobs']
    doc['claims'].append(claim);save('claim.json',claim)
for name in ('plan.local.json','preflight.json','cpu-preflight.json'):
    (root/name).write_bytes((job/name).read_bytes())
save('push-attempt.json',{'time':now().isoformat()})
result=api.kernels_push(str(job/'kernel'),timeout=str(pre['hard_wall_seconds']),acc='NvidiaTeslaT4').to_dict();save('push-result.json',result)
assert result['versionNumber']==1 and not result.get('invalidDatasetSources') and not result.get('invalidKernelSources') and not result.get('error')
actual=result['ref'].removeprefix('/code/');assert actual.split('/')[0]==owner
meta['id']=actual;(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
with edit_claims(handoff=str(bus/'A-NOW.md')) as doc:
    entry=next(c for c in doc['claims'] if c['job']==jobid)
    entry.update(status='running',kernel_slug=actual,submitted_at=now().isoformat(),notebook_version=1,next_status_after=(now()+datetime.timedelta(minutes=15)).isoformat())
share('kernels',actual)
with api.build_kaggle_client() as client:
    attached=metadata(client,{'kind':'kernels','ref':actual});save('attachment.private.json',attached)
    assert attached['isPrivate'] and attached['enableGpu']
    assert set(attached['datasetDataSources'])==set(meta['dataset_sources']) and set(attached['kernelDataSources'])==set(kernels)
save('privacy.json',{'verified_private':True,'group_editor_verified':True,'actual_input_read_verified':True})
record.update(status='RUNNING',submitted_at=now().isoformat(),expected_end=claim['expected_end'])
path=bus/'v251A-W2a-duplicates.json';tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(manifest,indent=2)+'\n');tmp.replace(path)
lines=(bus/'A-NOW.md').read_text().splitlines();lines[-2]='NEXT: '+a.account+' '+jobid+' RUNNING; collect when terminal; retain exact optimizer;fresh cosine;collect pilot verdict and final state;preserve eval pairs.';lines[-1]='Updated '+now().isoformat();(bus/'A-NOW.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({'arm':a.arm,'account':a.account,'submitted':True,'private_shared':True,'cap_hours':pre['estimate_hours']}),flush=True)
