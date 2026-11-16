"""Prepare or push one preapproved wave-one arm; no default GPU action."""
import argparse
import copy
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path[:0] = ['scripts','outputs/kaggle/group-sharing-20261105-01']
sys.path.insert(0, 'work/v23a')
from checkpoint_source import transfer_for, verify_dataset
from kaggle_claims import edit_claims
sys.path.insert(0, 'work/v22')
from friday_public_asr import resolve
from share_records import metadata, principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('mode',choices=['prepare','push'])
p.add_argument('account')
p.add_argument('arm')
a=p.parse_args()
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
now=lambda:datetime.datetime.now().astimezone()
bus=Path('outputs/handoff/v22');manifest=load(bus/'v23A-passed-pilot-inputs.json')
record=manifest['arms'][a.arm]
assert record['pilot_verdict']=='pass'
decision=load(bus/'v234-pilot-verdicts.json')['decisions'][record['pilot_variant']]
assert decision['status']=='COMPLETE' and decision['value']=='pass' and decision['job']==record['pilot_resume_job']
jobid=record['job'];job=Path('kaggle/jobs')/jobid
root=Path('outputs/kaggle')/jobid/'launch';root.mkdir(parents=True,exist_ok=True);root.chmod(0o700)
def save(name,value):
    dest=root/name;dest.write_text(json.dumps(value,indent=2,default=str)+'\n');dest.chmod(0o600)
pre,plan=load(job/'preflight.json'),load(job/'plan.local.json')
assert plan['authorization']=='USER-APPROVED v23.4-AB' and plan['training'] and not plan['smoke']
assert 'pilot' not in plan and plan['config']['arm_name']==a.arm and plan['config']['watchdog_seconds']==50
assert plan['pilot_continuation']['parent_job']==record['pilot_resume_job']
assert plan['pilot_continuation']['verdict']==decision
assert plan['hard_wall_seconds']+plan['pilot_continuation']['pilot_elapsed_seconds']<=39600
assert a.account != 'acc13', 'User-excluded account'
assert a.account==record['account'] and 0<plan['hard_wall_seconds']<=39600
allocation=load(bus/'v23A-A2-plan.json')
assert a.arm in manifest['arms']
assert a.account not in allocation['eval_pool_accounts']+allocation['excluded_accounts']
cutoff=None
if a.account in allocation['B_accounts']:
    assert a.arm=='F4syn'
    released=next(r for r in load(bus/'B2A.json')['released_to_A'] if r['account']==a.account)
    cutoff=datetime.datetime.fromisoformat(released['available_until'])-datetime.timedelta(minutes=15)
    assert now()+datetime.timedelta(seconds=plan['hard_wall_seconds'],minutes=10)<cutoff
else:
    allowed=allocation['F4syn']['candidate_accounts'] if a.arm=='F4syn' else [r['account'] for r in allocation['batch'] if r['arm']==a.arm]
    assert a.account in allowed
assert a.account not in [r['account'] for r in load(bus/'A2C.json').get('released_to_C',[])]
assert plan['resume']['parent_job']==record['pilot_resume_job']
parent_plan=load(Path('kaggle/jobs')/record['pilot_resume_job']/'plan.local.json')
assert plan['config'].get('synth_batch_snapshot')==parent_plan['config'].get('synth_batch_snapshot')
assert plan['config']['pool_pins']==parent_plan['config']['pool_pins']
assert plan['config']['arm']==parent_plan['config']['arm']
assert plan['config']['planned_updates']==parent_plan['config']['planned_updates']
assert sha(job/'plan.local.json')==record['control_sha256']==pre['plan_sha256']
assert sha(job/'kernel/notebook.ipynb')==pre['notebook_sha256']
assert load(job/'cpu-preflight.json')['passed']
checks=load(bus/'v234-pilot-readiness.json')
assert checks['full_suite']['passed'] and checks['ruff']['passed']
for name in ('v22_training.py','v22_worker.py','v22_evaluate.py','v23_synth_train.py','v23_synth_hold.py'):
    assert plan['pins']['scripts/'+name]==checks['source_sha256'][name]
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
selected_asr=resolve({'asr_for_eval':load(bus/'B2A.json')['asr_final']})
assert selected_asr['name']==plan['config']['asr_name'] and selected_asr['pins']==plan['config']['evaluation_spec']['asr_sha256']
kernels.append(selected_asr['source']['kernel'])
for i,ref in enumerate(kernels):
    with api.build_kaggle_client() as client:
        source_meta=metadata(client,{'kind':'kernels','ref':ref});assert source_meta['isPrivate']
    pattern='^'+re.escape(spec['adapter_directory']+'/adapter_config.json')+'$' if i==0 else selected_asr['source']['evidence_pattern']
    files,cursor=api.kernels_output(ref+'/'+str(1 if i==0 else selected_asr['source']['version']),str(source_read/str(i)),file_pattern=pattern,quiet=True,force=False,page_size=100)
    assert not cursor and files
    if i==0:assert any(sha(p)==spec['adapter_sha256']['adapter_config.json'] for p in files)
    else:
        pin=selected_asr['source']['evidence_sha256']
        assert any(sha(p)==pin for p in files) if pin else any(Path(p).name=='run.json' for p in files)
checkpoint_datasets=[]
if plan.get('resume'):
    parent=next(c for c in claims if c['job']==plan['resume']['parent_job'])
    assert parent['session'] in {'V22A','V23A'} and parent['job']==record['pilot_resume_job']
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
sources=checkpoint_datasets+record['dataset_sources']
for ref in sources:
    with api.build_kaggle_client() as client:
        assert metadata(client,{'kind':'datasets','ref':ref})['isPrivate']
api.dataset_download_file(sources[-1],'v22-worker.py',path=source_read,quiet=True,unzip=True)
assert sha(source_read/'v22-worker.py')==pre['worker_sha256']
meta={'id':owner+'/zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':sources,'competition_sources':[],'kernel_sources':kernels}
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
save('kernel-ready.json',{'time':now().isoformat(),'account':a.account,'job':jobid,'private_inputs_readable':True,'actual_worker_read':True,'source_checkpoint_read':True,'notebook_sha256':pre['notebook_sha256'],'plan_sha256':pre['plan_sha256'],'model_weights_downloaded':False})
record.update(account=a.account,status='KERNEL_PREPARED',kernel_sources=kernels)
path=bus/'v23A-passed-pilot-inputs.json';tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(manifest,indent=2)+'\n');tmp.replace(path)
if a.mode=='prepare':
    print(json.dumps({'arm':a.arm,'account':a.account,'status':'KERNEL_PREPARED','gpu_jobs_launched':0}),flush=True)
    raise SystemExit(0)
allocation=load(bus/'A2B.json').get('v22_2',{})
assert a.account not in allocation.get('eval_pool_account_plan',[]), 'Preserve the two eval accounts'
if cutoff:
    assert now()+datetime.timedelta(seconds=plan['hard_wall_seconds'],minutes=10)<cutoff
if a.arm!='F4syn':
    assert now()>=datetime.datetime.fromisoformat(load(bus/'v23A-A2-plan.json')['launch_not_before'])
assert load(bus/'B2A.json')['asr_final']['name']==plan['config']['asr_name'], 'Use the current B-promoted ASR'
lines=(bus/'A-NOW.md').read_text().splitlines()
lines[0]='v23-A (merged v23.1–v23.4) active, replaces v22* and all v23 addenda'
lines[-2]='NEXT: INTENDED '+a.account+' '+jobid+';passing pilot exact continuation;pilot plus continuation<=11h;frozen pools;claim before push.'
lines[-1]='Updated '+now().isoformat();(bus/'A-NOW.md').write_text('\n'.join(lines)+'\n')
with edit_claims(handoff=str(bus/'A-NOW.md')) as doc:
    assert not any(c['account']==a.account and c['status'] in {'running','claimed','reserved','unavailable'} for c in doc['claims'])
    assert not any(c['job']==jobid for c in doc['claims'])
    q=api.quota_view().gpu_quota
    remaining=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600
    assert remaining>=max(12 if a.arm=='F4syn' else 0,pre['estimate_hours']+0.7) and q.time_reserved.total_seconds()==0
    inventory=[]
    for kernel in api.kernels_list(mine=True,page_size=100,sort_by='dateRun'):
        if not kernel.ref:
            assert json.loads(kernel.to_json()).get('lastRunTime','').startswith('2010-04-01')
            continue
        assert kernel.ref!=meta['id'], 'Never overwrite an existing kernel'
        try:status=str(api.kernels_status(kernel.ref).status).split('.')[-1]
        except Exception as error:
            if getattr(getattr(error,'response',None),'status_code',None)!=404:raise
            status='NO_SAVED_SESSION_404'
        item={'ref':kernel.ref,'status':status}
        if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
            with api.build_kaggle_client() as client:existing=metadata(client,{'kind':'kernels','ref':kernel.ref})
            if status=='NO_SAVED_SESSION_404' and existing.get('currentVersionNumber') is None:
                last=datetime.datetime.fromisoformat(existing['lastRunTime'].replace('Z','+00:00'))
                assert last<now()-datetime.timedelta(days=1) and not q.time_reserved.total_seconds()
                item['preserved_unsaved_notebook']=True
            else:
                assert existing['enableGpu'] is False
                item['preserved_cpu_only']=True
        inventory.append(item)
    save('inventory.json',{'time':now().isoformat(),'remaining_hours':remaining,'quota':q.to_dict(),'kernels':inventory})
    claim={'account':a.account,'session':'V23A','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(seconds=pre['hard_wall_seconds'])).isoformat(),'gpu_hours_estimate':pre['estimate_hours'],'quota_at_claim':remaining,'authorization':'USER-APPROVED v23.4-AB','attempt':plan.get('retry',{}).get('attempt',1),'note':'v23 PASSED PILOT CONTINUATION '+a.arm+'; single GPU per process; GPU0 train/GPU1 eval; private pinned train pools; no test rows.'}
    doc['claims'].append(claim);save('claim.json',claim)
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
path=bus/'v23A-passed-pilot-inputs.json';tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(manifest,indent=2)+'\n');tmp.replace(path)
lines=(bus/'A-NOW.md').read_text().splitlines();lines[-2]='NEXT: '+a.account+' '+jobid+' RUNNING; collect when terminal; preserve exact state and public checkpoints;retain frozen training pools.';lines[-1]='Updated '+now().isoformat();(bus/'A-NOW.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({'arm':a.arm,'account':a.account,'submitted':True,'private_shared':True,'cap_hours':pre['estimate_hours']}),flush=True)
