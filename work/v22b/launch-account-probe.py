"""Verify newly authorized team accounts with a private, bounded GPU smoke."""
import datetime,json,os,sys,subprocess
from pathlib import Path
sys.path.insert(0,'.worktrees/ship/scripts')
from kaggle_claims import edit_claims
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
account=sys.argv[1];assert account in ('acc18','acc19','acc20')
folder=Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as client:
 req=IntrospectTokenRequest();req.token=client.api_token;identity=client.security.oauth_client.introspect_token(req);assert identity.active;owner=identity.username
q=api.quota_view().gpu_quota
assert q.time_reserved.total_seconds()==0
remaining=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600
assert remaining>3.1
now=lambda:datetime.datetime.now().astimezone()
inventory=[]
for k in api.kernels_list(mine=True,page_size=100,sort_by='dateRun'):
 if not k.ref:
  placeholder=json.loads(k.to_json())
  assert set(placeholder)<={'title','lastRunTime'} and placeholder.get('lastRunTime','').startswith('2010-04-01')
  inventory.append({'status':'ANCIENT_NO_REF_PLACEHOLDER','last_run_time':placeholder['lastRunTime']})
  continue
 try:status=str(api.kernels_status(k.ref).status).split('.')[-1]
 except Exception as e:
  if getattr(getattr(e,'response',None),'status_code',None)!=404:raise
  sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
  from share_records import metadata
  with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as inventory_client:
   current=metadata(inventory_client,{'kind':'kernels','ref':k.ref})
   assert current['enableGpu'] is False, '404 does not establish an idle GPU notebook'
  inventory.append({'ref':k.ref,'status':'NO_SAVED_SESSION_404_CPU_ONLY','enable_gpu':False,'preserved':True})
  continue
 if status not in ('COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED','NO_SAVED_SESSION_404_OLDER_THAN_2_DAYS'):
  sys.path.insert(0,'outputs/kaggle/group-sharing-20261105-01')
  from share_records import metadata
  with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as inventory_client:
   current=metadata(inventory_client,{'kind':'kernels','ref':k.ref})
   assert current['enableGpu'] is False, 'Account already has a nonterminal GPU job'
  inventory.append({'ref':k.ref,'status':status,'enable_gpu':False,'preserved':True})
  continue
 inventory.append({'ref':k.ref,'status':status})
jobid=f'v22b-{account}-gpu-smoke-01';job=Path('outputs/kaggle')/jobid;assert not job.exists()
root=Path('outputs/handoff/v22')/(jobid+'-launch');root.mkdir()
(job/'kernel').mkdir(parents=True);(job/'upload').mkdir()
code='''import json,subprocess,time,urllib.request,signal
from pathlib import Path
started=time.monotonic()
signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('GPU smoke exceeded 180 seconds')))
signal.alarm(180)
probe=subprocess.run(['nvidia-smi','--query-gpu=name,memory.total','--format=csv,noheader'],capture_output=True,text=True,check=True,timeout=30)
import torch
assert torch.cuda.is_available()
x=torch.ones((16,16),device='cuda');assert float((x@x).sum().item())==4096
with urllib.request.urlopen('https://pypi.org/pypi/pip/json',timeout=20) as response:assert response.status==200
result={'status':'complete','gpu_names':[torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())],'gpu_count':torch.cuda.device_count(),'torch_version':torch.__version__,'internet_ok':True,'cuda_operation_ok':True,'model_loaded':False,'elapsed_seconds':time.monotonic()-started}
Path('/kaggle/working/account-smoke.json').write_text(json.dumps(result,indent=2)+'\\n')
print(json.dumps(result),flush=True)
'''
compile(code,jobid,'exec')
nb={'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(True)}],'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}},'nbformat':4,'nbformat_minor':5}
(job/'kernel/notebook.ipynb').write_text(json.dumps(nb,indent=2)+'\n')
meta={'id':owner+'/notebook-zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':[],'competition_sources':[],'kernel_sources':[]}
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
(job/'upload/dataset-metadata.json').write_text(json.dumps({'id':owner+'/unused-no-dataset-created'})+'\n')
(root/'inventory.json').write_text(json.dumps({'checked_at':now().isoformat(),'quota':q.to_dict(),'kernels':inventory},indent=2,default=str)+'\n')
claim={'account':account,'session':'V22B','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(minutes=6)).isoformat(),'gpu_hours_estimate':0.1,'quota_at_claim':remaining,'note':'USER-APPROVED current chat: new-account CUDA and Internet readiness; 0.1 GPU-h cap, 180s code alarm and 360s kernel timeout; no model, data, labels or training.'}
with edit_claims(handoff='outputs/handoff/v22/B-NOW.md') as doc:
 assert sum(c.get('session')=='V22B' and c['status'] in ('claimed','running') for c in doc['claims'])<4
 assert not any(c['account']==account and c['status'] in ('running','claimed','unavailable') for c in doc['claims'])
 assert not any(c['job']==jobid for c in doc['claims']);doc['claims'].append(claim)
(root/'claim.json').write_text(json.dumps(claim,indent=2)+'\n')
try:
 result=api.kernels_push(str(job/'kernel'),timeout='360',acc='NvidiaTeslaT4').to_dict()
 (root/'push-result.json').write_text(json.dumps(result,indent=2,default=str)+'\n')
 assert result.get('versionNumber')==1
except Exception as e:
 (root/'push-error.json').write_text(json.dumps({'type':type(e).__name__},indent=2)+'\n')
 raise
actual=result['ref'].removeprefix('/code/');meta['id']=actual
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
with edit_claims(handoff='outputs/handoff/v22/B-NOW.md') as doc:
 c=next(c for c in doc['claims'] if c['job']==jobid);c.update(status='running',kernel_slug=actual,submitted_at=now().isoformat(),notebook_version=1,next_status_after=(now()+datetime.timedelta(minutes=6)).isoformat())
subprocess.run([sys.executable,'work/v207-gpu-readiness/share_smoke.py','kernels',str(root)],check=True)
print(json.dumps({'account':account,'job':jobid,'submitted':True,'private_shared':True,'quota_before':remaining}),flush=True)
