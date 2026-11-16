import copy,datetime,hashlib,json,os,sys
from pathlib import Path
sys.path.insert(0,'scripts')
from kaggle_claims import edit_claims
account,jobid=sys.argv[1:];assert account in {'acc9'} and jobid in {'v20-i05-specialist-h50-02'}
job=Path('kaggle/jobs')/jobid;out=Path('outputs/kaggle')/jobid;out.mkdir(parents=True,exist_ok=True)
root=out/'launch';root.mkdir(exist_ok=True);assert not (root/'push-attempt.json').exists()
load=lambda p:json.loads(Path(p).read_text());now=lambda:datetime.datetime.now().astimezone()
def save(name,v):(root/name).write_text(json.dumps(v,indent=2,default=str)+'\n')
pre=load(job/'preflight.json');meta=load(job/'kernel/kernel-metadata.json')
assert pre['estimate_hours']==0.38 and pre['hard_wall_seconds']==1368 and not pre['evaluation_labels_uploaded'] and not pre['final_states_uploaded']
assert pre['notebook_sha256']==hashlib.sha256((job/'kernel/notebook.ipynb').read_bytes()).hexdigest() and meta['is_private'] is True
assert pre['variant'] in Path('outputs/handoff/v20/BOARD.md').read_text()
assert pre['authorization']=='DECIDED v20.5' and pre['attempt']==2
cpu=load(job/'cpu-preflight.json');assert cpu['bootstrap_pass'] and cpu['notebook_sha256']==pre['notebook_sha256']
assert not any(x['job']==jobid for x in load('outputs/handoff/kaggle-claims.json')['claims'])
previous=[c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job'].startswith('v20-i05-specialist-h50-')]
assert len(previous)==1 and previous[0]['status']=='done'
assert previous[0]['gpu_hours_actual']+pre['estimate_hours']<=pre['original_cap_hours']==.75
assert pre['suppress_reasoning'] is True
folder=Path(load('kaggle/accounts.local.json')[account]).expanduser();os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip();os.environ['KAGGLE_CONFIG_DIR']=str(folder)
from kaggle.api.kaggle_api_extended import KaggleApi
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata,principals
api=KaggleApi();api.authenticate()
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
 request=IntrospectTokenRequest();request.token=c.api_token;identity=c.security.oauth_client.introspect_token(request);assert identity.active;owner=identity.username
 for kind,key in [('kernels','kernel_sources'),('datasets','dataset_sources')]:
  for ref in meta[key]:assert metadata(c,{'kind':kind,'ref':ref})['isPrivate'] is True
meta['id']=meta['id'].replace('<KAGGLE_OWNER>',owner);(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
q=api.quota_view().gpu_quota;remaining=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600
reserve=0 if account=='acc7' and jobid=='v20-i03-compact-b-01' else 3
assert remaining>=pre['estimate_hours']+reserve
inventory=[]
for kernel in api.kernels_list(mine=True,page_size=100,sort_by='dateRun'):
 info=json.loads(kernel.to_json());last=info.get('lastRunTime')
 if last and datetime.datetime.fromisoformat(last.replace('Z','+00:00'))<now()-datetime.timedelta(days=2):continue
 status=str(api.kernels_status(kernel.ref).status).split('.')[-1];inventory.append({'ref':kernel.ref,'status':status});assert status in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}
save('inventory.json',{'time':now().isoformat(),'kernels':inventory,'remaining':remaining})
for ref in meta['dataset_sources']:assert json.loads(api.dataset_status(ref,format='json'))['status']=='ready'
claim={'account':account,'session':'V20','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(hours=pre['estimate_hours'])).isoformat(),'gpu_hours_estimate':pre['estimate_hours'],'quota_at_claim':remaining,'authorization':'DECIDED v20.5','attempt':2,'note':pre['variant']+' USER PRE-APPROVED v20.6; diagnosed no-thinking specialist H50 repair; fixed G0 gate unchanged; private; 1368s cap; no evaluation labels/final states'}
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
 assert sum(c['status'] in {'running','claimed'} for c in doc['claims'])<4
 assert not any(c['account']==account and c['status'] in {'running','claimed','unavailable'} for c in doc['claims'])
 assert not any(c['job']==jobid for c in doc['claims']);doc['claims'].append(claim)
save('claim.json',claim);save('push-attempt.json',{'time':now().isoformat()})
result=api.kernels_push(str(job/'kernel'),acc='NvidiaTeslaT4').to_dict();save('push-result.json',result)
assert result['versionNumber']==1
actual=result['ref'].removeprefix('/code/');assert actual.split('/')[0]==owner and actual.endswith('zaic26-'+jobid)
meta['id']=actual;(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
 c=next(c for c in doc['claims'] if c['job']==jobid);c.update(status='running',submitted_at=now().isoformat(),kernel_slug=actual,notebook_version=1,next_status_after=(now()+datetime.timedelta(minutes=15)).isoformat())
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
 r={'kind':'kernels','ref':actual};m=metadata(c,r);assert m['isPrivate'] is True
 resource={'type':'KAGGLE_RESOURCE_TYPE_KERNELS','id':m['id']};request=GetIamPolicyRequest.from_dict({'resourceId':resource});before=c.security.iam_client.get_iam_policy(request).to_dict();assert before['owner']['user']['avatar']['userName']==owner
 receipt={'account':account,'ref':actual,'metadata_before':m,'policy_before':before,'verified':False};save('sharing-kernels.json',receipt)
 bindings=copy.deepcopy(before.get('bindings',[]));editor='CANONICAL_ROLE_EDITOR';target=next((b for b in bindings if b['role']==editor),None)
 if target is None:target={'role':editor,'members':[]};bindings.append(target)
 if not any(x.get('group',{}).get('id')==5572999 for x in target.setdefault('members',[])):
  target.setdefault('members',[]).append({'group':{'id':5572999}});body={'resourceId':resource,'policy':{'bindings':bindings}}
  receipt['request']=body;save('sharing-kernels.json',receipt);c.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict(body))
 after=c.security.iam_client.get_iam_policy(request).to_dict();aftermeta=metadata(c,r)
 assert before['owner']==after['owner'] and principals(before)<=principals(after) and aftermeta['isPrivate'] is True and aftermeta['id']==m['id']
 assert any(x.get('group',{}).get('id')==5572999 for b in after['bindings'] if b['role']==editor for x in b.get('members',[]))
 receipt.update(policy_after=after,metadata_after=aftermeta,verified=True,private_after=True);save('sharing-kernels.json',receipt)
save('privacy.json',{'verified_private':True,'group_sharing':'verified competition group Editor'})
print(json.dumps({'job':jobid,'account':account,'submitted':True,'private_shared':True}),flush=True)
