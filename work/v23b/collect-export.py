"""Collect the exact B2 export, create its private dataset and release only its claim."""
import json,sys
from pathlib import Path
from kaggle_common import authenticate,share,load,sha,now,BUS,edit_claims,atomic_json,locked
JOB='v23b-wpm-e6-export-01'
api,owner=authenticate('acc19')
claim=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==JOB)
out=Path('outputs/kaggle')/JOB;dest=out/'collected';dest.mkdir(parents=True,exist_ok=True)
status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
stamp=now()
with edit_claims(handoff=str(BUS/'B-NOW.md')) as d:
 c=next(c for c in d['claims'] if c['job']==JOB);c.update(last_remote_status=status,last_verified_at=stamp.isoformat())
if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
 print(json.dumps({'job':JOB,'status':status}));sys.exit(0)
pattern=r'^(publication[.]json|install[.]log|asr-eval/W-PM/[^/]+[.]json)$'
token=None
while True:
 files,token=api.kernels_output(claim['kernel_slug']+'/1',str(dest),file_pattern=pattern,quiet=True,force=False,page_size=100,page_token=token)
 if not token:break
if status!='COMPLETE' or not (dest/'publication.json').exists():
 print(json.dumps({'job':JOB,'status':status,'publication':'MISSING','diagnose':str(dest)}));sys.exit(1)
receipt=load(dest/'publication.json');exportpath=dest/'asr-eval/W-PM/export.json';export=load(exportpath)
assert receipt['status']=='UPLOADED_DATASET_CREATE_PENDING' and receipt['export_sha256']==sha(exportpath)
assert receipt['files_sha256']==export['files_sha256']
assert export['parameters_conservative']+4411424256<6000000000
assert load(out/'launch/privacy.json')['private']
slug='zaic26-wpm-e6-inference-v23b'
dataset=owner+'/'+slug
if not (out/'dataset-create.json').exists():
 from kagglesdk.datasets.types.dataset_api_service import ApiCreateDatasetRequest,ApiDatasetNewFile
 slots=load(out/'upload-slots.private.json')
 req=ApiCreateDatasetRequest();req.owner_slug=owner;req.slug=slug;req.title='ZAIC26 WPM epoch6 inference candidate';req.license_name='other';req.is_private=True
 req.description='Private PhoWhisper-medium epoch6 inference candidate. BSD-3-Clause original model; train-only fine-tuning; source export SHA256 '+sha(exportpath)
 req.files=[]
 for name in sorted(slots):
  assert slots[name]['size']==export['files_bytes'][name]
  f=ApiDatasetNewFile();f.token=slots[name]['token'];req.files.append(f)
 atomic_json(out/'dataset-create-attempt.json',{'time':now().isoformat(),'slug':dataset})
 with api.build_kaggle_client() as client:response=client.datasets.dataset_api_client.create_dataset(req)
 atomic_json(out/'dataset-create.json',response.to_dict())
 print(json.dumps({'dataset_created':True,'private':True}),flush=True)
try:
 state=json.loads(api.dataset_status(dataset,format='json'))['status']
except Exception as e:
 if getattr(getattr(e,'response',None),'status_code',None)!=403:raise
 state='processing'

if state!='ready':
 print(json.dumps({'job':JOB,'dataset_status':state}));sys.exit(0)
share(api,owner,'datasets',dataset,out/'dataset-privacy.json')
record={**export,'kaggle_slug':dataset,'source_type':'private_dataset','dataset_slug':dataset,'dataset_version':1,'model_path':'.','model_subdirectory':'.','export_job':JOB,'export_kernel_slug':claim['kernel_slug'],'metadata_path':str(exportpath.parent),'export_receipt':str(exportpath),'export_receipt_sha256':sha(exportpath),'sha256':export['files_sha256']['model.safetensors'],'status':'READY_FOR_B2_PUBLIC','time':now().isoformat()}
atomic_json(BUS/'asr-wpm-epoch6-candidate.json',record)
with locked(BUS/'B2A.json'):
 d=load(BUS/'B2A.json');d['asr_epoch6_candidate']=record;d['updated']=now().isoformat();atomic_json(BUS/'B2A.json',d)
with edit_claims(handoff=str(BUS/'B-NOW.md')) as d:
 c=next(c for c in d['claims'] if c['job']==JOB);c.update(status='done',collected_at=now().isoformat(),gpu_hours_actual=0)
atomic_json(dest/'collection.json',{'job':JOB,'status':'COMPLETE','private_group_shared':True,'export_sha256':sha(exportpath),'time':now().isoformat(),'weights_downloaded':False})
print(json.dumps({'job':JOB,'status':'READY_FOR_PUBLIC','params':export['parameters_conservative'],'total':export['parameters_conservative']+4411424256,'model_sha256':record['sha256']}))
