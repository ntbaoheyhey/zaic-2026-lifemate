"""Export a completed B8 checkpoint and decode the fixed inference-only public20."""
import argparse
import base64
import json
import re
import time
from pathlib import Path
from kaggle_common import BUS,authenticate,atomic_json,launch,load,locked,metadata,now,sha,share
from v22_asr_sanity import MANIFEST,prepare,verify
from v23_asr_wpl_result import completed_selection

parser=argparse.ArgumentParser()
parser.add_argument('--training-job',required=True)
parser.add_argument('--account',choices=['acc18','acc19','acc20'],required=True)
parser.add_argument('--launch',action='store_true')
parser.add_argument('--attempt',type=int,choices=[1,2,3],default=1)
a=parser.parse_args()
assert re.fullmatch(r'v23b-wpl-all-continue-0[1-3]',a.training_job)
result=load(BUS/(a.training_job+'-training.json'))
assert result['status']=='TRAINING_COMPLETE' and result['completed_epochs']==4
assert sha(result['collection'])==result['collection_sha256']
train=Path('outputs/kaggle')/a.training_job/'collected/wpl-continuation'
train_plan=load(Path('kaggle/jobs')/a.training_job/'cpu-preflight.json')
selected=load(BUS/'asr-final-wpl-epoch4.json')
selection=completed_selection(train,selected,train_plan['clips_sha256'])
assert selection==load(result['selection_path']) and sha(result['selection_path'])==result['selection_sha256']
jobid=f'v23b-wpl-all-export-{a.attempt:02d}'
job=Path('kaggle/jobs')/jobid
out=Path('outputs/kaggle')/jobid
assert not (out/'launch/push-attempt.json').exists()
sanity=job/'input/public-sanity'
if not (sanity/MANIFEST).exists():prepare(Path.home()/'Downloads/train+public_test',sanity)
verify(sanity,sha(sanity/MANIFEST))
names=['scripts/v22_asr_train.py','scripts/v22_asr_export.py','scripts/v22_asr_pair.py','scripts/v22_release_qualify.py',
       'scripts/count_model_tensors.py','scripts/v22_asr_sanity.py','scripts/v22_release_asr.py',
       'scripts/v22_asr_resume.py','scripts/v23_asr_wpl_result.py','src/lifemate/__init__.py',
       'src/lifemate/data.py','src/lifemate/asr.py','src/lifemate/numerics.py','src/lifemate/run_io.py']
files={name:Path(name).read_bytes() for name in names}
plan={'job':jobid,'source_job':a.training_job,'recipe':selection,
      'selected':selected,'manifest_sha256':train_plan['clips_sha256'],
      'public_sanity_manifest_sha256':sha(sanity/MANIFEST),
      'training_receipts_sha256':{name:sha(train/name) for name in ('identity.json','best.json','complete.json','latest/resume.json','best/resume.json')},
      'source_sha256':{name:sha(name) for name in names},'public_audio_training':False}
# Only the immutable selection fields are needed in the remote export worker.
plan['selected']={k:selected[k] for k in ('name','epoch','revision','repo','public_score','adoption_threshold','public_sha256','sha256','cer','licence','release_date')}
payload={name:base64.b64encode(raw).decode() for name,raw in files.items()}
code='''import base64,hashlib,json,os,subprocess,sys
from pathlib import Path
plan=PLAN_LITERAL
payload=PAYLOAD_LITERAL
stage=Path('/kaggle/temp/v23b-b8-export');stage.mkdir(parents=True,exist_ok=False)
for name,encoded in payload.items():
 raw=base64.b64decode(encoded,validate=True)
 assert hashlib.sha256(raw).hexdigest()==plan['source_sha256'][name]
 p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
sys.path[:0]=[str(stage/'scripts'),str(stage/'src')]
os.environ['CUDA_VISIBLE_DEVICES']='0'
os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
os.environ['TOKENIZERS_PARALLELISM']='false'
work=Path('/kaggle/working')
with (work/'install.log').open('x') as log:
 subprocess.run([sys.executable,'-m','pip','uninstall','-y','torchao'],stdout=log,stderr=subprocess.STDOUT,check=False,timeout=120)
 subprocess.run([sys.executable,'-m','pip','install','--only-binary=:all:','torch==2.11.0','transformers==5.13.0','accelerate==1.12.0','safetensors==0.8.0','huggingface-hub==1.10.1','tokenizers==0.22.2','numpy==2.1.3'],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
from v22_asr_resume import digest,read_parent
from v23_asr_wpl_result import completed_selection
from v22_asr_export import export
from v22_asr_sanity import MANIFEST,run
from lifemate.run_io import atomic_json
roots=[p.parent for p in Path('/kaggle/input').rglob('best.json') if digest(p)==plan['training_receipts_sha256']['best.json']]
assert len(roots)==1
final=roots[0]
for name,pin in plan['training_receipts_sha256'].items():assert digest(final/name)==pin
record=read_parent(final/'best','W-PL',plan['manifest_sha256'],mode='final')
assert record['epoch']==5 and record['cursor']==0
assert completed_selection(final,plan['selected'],plan['manifest_sha256'])==plan['recipe']
selection=stage/'selection.json';atomic_json(selection,plan['recipe'])
export_dir=work/'asr-followup/export'
export(final,selection,export_dir)
inputs=[p.parent for p in Path('/kaggle/input').rglob(MANIFEST) if digest(p)==plan['public_sanity_manifest_sha256']]
assert len(inputs)==1
sanity=run(export_dir,inputs[0],plan['public_sanity_manifest_sha256'],work/'asr-followup/public-sanity')
atomic_json(work/'asr-followup/recipe.json',plan)
print(json.dumps({'status':'EXPORTED_PUBLIC20_REVIEW_PENDING','clips':sanity['clips'],'empty':sanity['empty']}),flush=True)
'''.replace('PLAN_LITERAL',repr(plan)).replace('PAYLOAD_LITERAL',repr(payload))
compile(code,jobid,'exec')
(job/'kernel').mkdir(parents=True,exist_ok=True)
atomic_json(job/'kernel/notebook.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'name':'python3','language':'python','display_name':'Python 3'}},'cells':[{'cell_type':'code','id':'b8-export-sanity','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(True)}]})
atomic_json(job/'cpu-preflight.json',{**plan,'status':'CPU_READY_REAL_TRAINING_VERIFIED','notebook_sha256':sha(job/'kernel/notebook.ipynb'),'training_result_sha256':sha(BUS/(a.training_job+'-training.json'))})
if not a.launch:
 print('B8 export prepared; completed fourth epoch verified; no remote action');raise SystemExit
api,owner=authenticate(a.account)
with api.build_kaggle_client() as client:assert metadata(client,{'kind':'kernels','ref':result['kernel_slug']})['isPrivate']
extra=owner+'/'+jobid+'-sanity'
launch_out=out/'launch';launch_out.mkdir(parents=True,exist_ok=True)
atomic_json(job/'input/dataset-metadata.json',{'id':extra,'title':'ZAIC26 W-PL all-train post-fit sanity audio','licenses':[{'name':'other'}]})
if not (launch_out/'dataset-create.json').exists():
 assert not (launch_out/'dataset-attempt.json').exists(),'Reconcile prior dataset creation'
 atomic_json(launch_out/'dataset-attempt.json',{'time':now().isoformat()})
 created=api.dataset_create_new(str(job/'input'),public=False,quiet=True,convert_to_csv=False,dir_mode='zip').to_dict()
 atomic_json(launch_out/'dataset-create.json',created);assert not created.get('error')
for _ in range(30):
 try:ready=json.loads(api.dataset_status(extra,format='json'))['status']=='ready'
 except Exception as e:
  if getattr(getattr(e,'response',None),'status_code',None)!=403:raise
  ready=False
 if ready:break
 time.sleep(1)
else:raise RuntimeError('Sanity dataset processing; preserve existing creation')
share(api,owner,'datasets',extra,launch_out/'input-privacy.json')
listing=api.dataset_list_files(extra,page_size=100).to_dict()
assert not listing.get('nextPageToken')
assert len(listing['datasetFiles'])==21 and sum(x['name'].endswith('.wav') for x in listing['datasetFiles'])==20
atomic_json(launch_out/'input-file-list.json',listing)
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';lines=p.read_text().splitlines()
 lines=[f'B8: export+public20 sanity INTENT {jobid} {a.account};training fixed;public audio inference only.' if x.startswith('B8') else x for x in lines]
 lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
actual=launch(a.account,jobid,api,owner,gpu=True,attempt=a.attempt,kernels=[result['kernel_slug']],datasets=[extra],seconds=1800,note='B8 completed fixed4epoch checkpoint;FP16 ASR inference export+20 public audio sanity;no training;oneGPU;private/group;not release packaging. Attempt2 fixes missing read_audio module in isolated sanity payload.')
with locked(BUS/'B2A.json'):
 p=BUS/'B2A.json';d=load(p);d['asr_wpl_all_candidate'].update(status='EXPORT_SANITY_RUNNING',export_job=jobid,export_kernel_slug=actual);d['updated']=now().isoformat();atomic_json(p,d)
