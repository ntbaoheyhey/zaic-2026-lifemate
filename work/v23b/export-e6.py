"""Export and upload the held-out e6 ASR on private Kaggle CPU, without local tensors."""
import base64,hashlib,json,sys,time
from pathlib import Path
from kaggle_common import authenticate,launch,load,sha,BUS,atomic_json
JOB='v23b-wpm-e6-export-01'
job=Path('kaggle/jobs')/JOB;kernel=job/'kernel';kernel.mkdir(parents=True,exist_ok=True)
out=Path('outputs/kaggle')/JOB;out.mkdir(parents=True,exist_ok=True)
api,owner=authenticate('acc19')
best=Path('outputs/kaggle/v22b-asr-wpm-continue-01/collected/asr-screen/W-PM')
baseline=load('outputs/kaggle/v22b-asr-pair-01/collected/asr-eval/W-PM/export.json')
selection={k:load(best/'best.json')[k] for k in ['repo','revision','epoch','cer']}
selection.update(name='W-PM',kind='whisper',best_receipt_sha256=sha(best/'best.json'),local_score_sha256=sha(best/'epoch-06-score.json'))
from kagglesdk.blobs.types.blob_api_service import ApiBlobType,ApiStartBlobUploadRequest
slotpath=out/'upload-slots.private.json'
slots=load(slotpath) if slotpath.exists() else {}
for name,size in baseline['files_bytes'].items():
 if name in slots:continue
 request=ApiStartBlobUploadRequest();request.type=ApiBlobType.DATASET;request.name=name;request.content_length=size;request.last_modified_epoch_seconds=int(time.time())
 with api.build_kaggle_client() as client:r=client.blobs.blob_api_client.start_blob_upload(request)
 assert r.create_url.startswith('https://') and r.token
 slots[name]={'url':r.create_url,'token':r.token,'size':size}
 atomic_json(slotpath,slots);slotpath.chmod(0o600)
sources={}
for name in ['scripts/v22_asr_eval_export.py','scripts/v22_asr_pair.py','scripts/v22_release_qualify.py','scripts/count_model_tensors.py','scripts/v22_asr_publish.py','src/lifemate/__init__.py','src/lifemate/data.py','src/lifemate/run_io.py']:
 sources[name]=base64.b64encode(Path(name).read_bytes()).decode()
plan={'selection':selection,'checkpoint_sha256':load(best/'best/resume.json')['files_sha256'],'files_bytes':baseline['files_bytes'],'uploads':{n:s['url'] for n,s in slots.items()},'sources':sources}
code="""import base64,hashlib,json,os,subprocess,sys,time
from pathlib import Path
started=time.monotonic()
plan=PLAN_LITERAL
stage=Path('/kaggle/temp/v23b-e6-export');stage.mkdir(parents=True,exist_ok=True)
for name,encoded in plan['sources'].items():
 p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(base64.b64decode(encoded))
sys.path[:0]=[str(stage/'scripts'),str(stage/'src')]
with Path('/kaggle/working/install.log').open('w') as log:
 subprocess.run([sys.executable,'-m','pip','uninstall','-y','torchao'],stdout=log,stderr=subprocess.STDOUT,check=False)
 subprocess.run([sys.executable,'-m','pip','install','transformers==5.13.0','accelerate==1.12.0','safetensors==0.8.0','huggingface-hub==1.10.1','tokenizers==0.22.2'],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
from v22_asr_pair import locate_candidate,digest
from v22_asr_eval_export import export_for_eval
checkpoint=locate_candidate('/kaggle/input',plan['selection'])
for name,pin in plan['checkpoint_sha256'].items():
 if name=='train-state.pt':continue
 assert digest(checkpoint/name)==pin,'Source checkpoint changed'
target=Path('/kaggle/working/asr-eval/W-PM')
record=export_for_eval(checkpoint,plan['selection'],target)
assert record['parameters_conservative']==763857920
assert record['parameters_conservative']+4411424256<6000000000
assert record['files_bytes']==plan['files_bytes'],'Export file sizes changed; do not use wrong slots'
record.update(licence='bsd-3-clause',release_date='2024-02-18',status='EXPORTED_INFERENCE_CANDIDATE',conservative_total=record['parameters_conservative']+4411424256,source_job='v22b-asr-wpm-continue-01',training_scope='ASR_TRAIN4502; ASR_DEV534 held out',decode_seconds_per_sample_T4=1.7774350700526191)
(target/'export.json').write_text(json.dumps(record,indent=2)+'\\n')
from v22_asr_publish import upload_file
import requests
try:
 with requests.Session() as session:
  for name,url in plan['uploads'].items():
   upload_file(target/name,url,session,started+1700)
   print(json.dumps({'uploaded':name,'sha256':record['files_sha256'][name]}),flush=True)
except Exception as e:
 print(type(e).__name__+': scoped upload failed; URLs suppressed',flush=True)
 raise RuntimeError('Scoped model upload failed') from None
receipt={'status':'UPLOADED_DATASET_CREATE_PENDING','export_sha256':digest(target/'export.json'),'files_sha256':record['files_sha256'],'files_bytes':record['files_bytes'],'api_credentials_received':False,'weights_downloaded_to_mac':False,'elapsed_seconds':time.monotonic()-started}
Path('/kaggle/working/publication.json').write_text(json.dumps(receipt,indent=2)+'\\n')
print(json.dumps({'status':receipt['status'],'parameters':record['parameters_conservative'],'total':record['conservative_total']}),flush=True)
"""
code=code.replace('PLAN_LITERAL',repr(plan));compile(code,'v23b-e6-export','exec')
nb={'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}},'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(True)}]}
atomic_json(kernel/'notebook.ipynb',nb);(kernel/'notebook.ipynb').chmod(0o600)
claims=load('outputs/handoff/kaggle-claims.json')['claims'];source=next(c['kernel_slug'] for c in claims if c['job']=='v22b-asr-wpm-continue-01')
atomic_json(out/'preflight.json',{'passed':True,'purpose':'B2 inference ASR export and private dataset upload only','source_best_sha256':selection['best_receipt_sha256'],'source_epoch':6,'notebook_sha256':sha(kernel/'notebook.ipynb'),'local_weights':False,'no_release_artifacts':True})
launch('acc19',JOB,api,owner,gpu=False,kernels=[source],datasets=[],seconds=1800,note='B2 CPU-only epoch6 FP16 inference export and scoped private dataset upload; no local tensors; no release packaging; no public audio or labels.')
