"""Launch the retained epoch-one evaluation after private-source checks."""
import base64,copy,datetime,hashlib,json,os,sys,time
from pathlib import Path
sys.path[:0]=['scripts','outputs/kaggle/group-sharing-20261105-01']
from kaggle_claims import edit_claims
from share_records import metadata,principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest,SetIamPolicyRequest
account='acc11';jobid='v20-g1-b02-i10-eval-03'
job=Path('kaggle/jobs')/jobid;root=Path('outputs/kaggle')/jobid/'launch'
root.mkdir(parents=True,exist_ok=True)
load=lambda p:json.loads(Path(p).read_text());now=lambda:datetime.datetime.now().astimezone()
def save(name,obj):
 p=root/name;p.write_text(json.dumps(obj,indent=2,default=str)+'\n');p.chmod(0o600)
pre=load(job/'preflight.json');plan=load(job/'plan.local.json');spec=json.loads(base64.b64decode(plan['files']['spec.json']))
assert pre['authorization']=='USER-APPROVED v20.8'
assert hashlib.sha256((job/'kernel/notebook.ipynb').read_bytes()).hexdigest()==pre['notebook_sha256']
assert load(job/'cpu-preflight.json')['passed']
assert not (root/'push-attempt.json').exists(),'Reconcile the existing push'
assert not any(c['job']==jobid for c in load('outputs/handoff/kaggle-claims.json')['claims'])
parent_cost=load('outputs/kaggle/v20-g1-b-02/collected/collection.json')['gpu_hours_actual']
assert parent_cost+pre['estimate_hours']<=12
mapping=load('kaggle/accounts.local.json');folder=Path(mapping[account]).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(folder);os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
with api.build_kaggle_client() as client:
 req=IntrospectTokenRequest();req.token=client.api_token;ident=client.security.oauth_client.introspect_token(req);assert ident.active;owner=ident.username
helper=Path('work/v208-i08/launch.py').read_text();start=helper.index('def share(kind,ref):');end=helper.index("\nwith KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:",start);exec(helper[start:end],globals())
transfer=load('work/v208-g1-recovery/dataset-transfer/transfer.json')
assert transfer['private'] and transfer['group_editor_verified']
checkpoint=load('work/v208-g1-recovery/dataset-transfer/dataset-attempt.private.json')['ref']
assert checkpoint.split('/')[0]==owner
assert json.loads(api.dataset_status(checkpoint,format='json'))['status']=='ready'
with api.build_kaggle_client() as client:
 assert metadata(client,{'kind':'datasets','ref':checkpoint})['isPrivate']
listing=api.dataset_list_files(checkpoint,page_size=100).to_dict()
save('checkpoint-files.private.json',listing)
assert not listing.get('nextPageToken')
listed={f['name'] for f in listing['datasetFiles']}
assert listed=={Path(f['file']).name for f in transfer['files']},'Private transfer must contain the five pinned flattened files'
source_read=root/'source-read';source_read.mkdir(exist_ok=True)
for name,pin in [('fit/epoch-001/adapter_config.json',spec['adapter_sha256']['adapter_config.json']),('fit/epoch-001/progress.json',spec['checkpoint_record_sha256']),('input-provenance.json',spec['training_provenance_sha256'])]:
 api.dataset_download_file(checkpoint,Path(name).name,path=source_read,quiet=True,unzip=True)
 candidates=[p for p in source_read.rglob(Path(name).name) if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==pin]
 assert len(candidates)==1,'Actual private checkpoint file read must match the epoch receipt'
kernels=load('kaggle/jobs/v20-g1-b-02/kernel/kernel-metadata.json')['kernel_sources']
assert len(kernels)==1
with api.build_kaggle_client() as client:
 for ref in kernels:assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
assert load('work/v208/asr-access.json')['actual_metadata_file_read']
files,cursor=api.kernels_output(kernels[0]+'/1',str(source_read/'asr'),file_pattern=r'^asr-lora-result/run[.]json$',quiet=True,force=False,page_size=100)
assert not cursor and any(Path(p).name=='run.json' for p in files)
save('source-access.json',{'private':True,'flattened_checkpoint_reconstruction_tested':True,'three_actual_small_file_hashes_match':True,'asr_metadata_read':True,'worker_verifies_all_tensor_hashes_before_model_load':True})
input_source=owner+'/'+jobid+'-input'
(job/'input/dataset-metadata.json').write_text(json.dumps({'id':input_source,'title':'ZAIC '+jobid+' private visible inputs','licenses':[{'name':'other'}]}))
if not (root/'dataset-attempt.json').exists():
 save('dataset-attempt.json',{'time':now().isoformat()})
 result=api.dataset_create_new(str(job/'input'),public=False,quiet=True,convert_to_csv=False).to_dict();save('dataset-create.json',result)
 assert not result.get('error')
for _ in range(36):
 if json.loads(api.dataset_status(input_source,format='json'))['status']=='ready':break
 time.sleep(5)
else:raise RuntimeError('Dataset pending;reconcile without duplicate create')
share('datasets',input_source)
sources=[input_source,checkpoint]
q=api.quota_view().gpu_quota;remaining=(q.total_time_allowed-q.time_used-q.time_reserved).total_seconds()/3600
assert remaining>=pre['estimate_hours'] and q.time_reserved.total_seconds()==0
inventory=[]
for kernel in api.kernels_list(mine=True,page_size=100,sort_by='dateRun'):
 info=json.loads(kernel.to_json());last=info.get('lastRunTime')
 if last and datetime.datetime.fromisoformat(last.replace('Z','+00:00'))<now()-datetime.timedelta(days=2):continue
 status=str(api.kernels_status(kernel.ref).status).split('.')[-1];row={'ref':kernel.ref,'status':status}
 if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
  with api.build_kaggle_client() as client:assert metadata(client,{'kind':'kernels','ref':kernel.ref})['enableGpu'] is False
  row['preserved_cpu_only']=True
 inventory.append(row)
save('inventory.json',{'time':now().isoformat(),'remaining_hours':remaining,'quota':q.to_dict(),'kernels':inventory})
meta={'id':owner+'/notebook-zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':sources,'competition_sources':[],'kernel_sources':kernels}
(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
claim={'account':account,'session':'V20','job':jobid,'kernel_slug':meta['id'],'status':'claimed','claimed_at':now().isoformat(),'expected_end':(now()+datetime.timedelta(seconds=pre['hard_wall_seconds'])).isoformat(),'gpu_hours_estimate':pre['estimate_hours'],'quota_at_claim':remaining,'authorization':'USER-APPROVED v20.8','attempt':1,'parent_job':'v20-g1-b-02','parent_measured_hours':parent_cost,'note':'Retained G1 epoch1 full H150/A152 with I10 and repaired ASR staging;one GPU/process;3h charged to parent12h;local scoring;no training/evaluation labels/final states.'}
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
 assert not any(c['account']==account and c['status'] in {'running','claimed','unavailable'} for c in doc['claims'])
 assert not any(c['job']==jobid for c in doc['claims']);doc['claims'].append(claim)
save('claim.json',claim);save('push-attempt.json',{'time':now().isoformat()})
result=api.kernels_push(str(job/'kernel'),timeout=str(pre['hard_wall_seconds']),acc='NvidiaTeslaT4').to_dict();save('push-result.json',result)
assert result['versionNumber']==1
assert not result.get('invalidDatasetSources') and not result.get('invalidKernelSources') and not result.get('error')
actual=result['ref'].removeprefix('/code/');assert actual.split('/')[0]==owner
meta['id']=actual;(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
 c=next(c for c in doc['claims'] if c['job']==jobid);c.update(status='running',submitted_at=now().isoformat(),kernel_slug=actual,notebook_version=1,next_status_after=(now()+datetime.timedelta(minutes=15)).isoformat())
share('kernels',actual)
with api.build_kaggle_client() as client:
 m=metadata(client,{'kind':'kernels','ref':actual});save('attachment.private.json',m)
 assert m['isPrivate'] and m['enableGpu'] and len(m.get('datasetDataSources',[]))==2 and len(m.get('kernelDataSources',[]))==1
save('privacy.json',{'verified_private':True,'group_editor_verified':True,'source_reads_verified':True,'two_datasets_and_asr_attached':True})
print(json.dumps({'job':jobid,'account':account,'submitted':True,'private_shared':True,'cap_hours':pre['estimate_hours'],'parent_plus_evaluation_cap_hours':parent_cost+pre['estimate_hours']}),flush=True)
