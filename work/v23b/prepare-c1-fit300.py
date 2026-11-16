"""Prepare C's train-only 300-clip diagnosis using the unchanged e4 ASR_DEV path."""
import base64,json,hashlib
from pathlib import Path
from kaggle_common import load,sha,atomic_json,BUS
JOB='v23b-c1-fit300-01'
request=next(r for r in load(BUS/'C2B.json')['gpu_requests'] if r['id']=='C1-fit300')
assert request['leak_check']=='pass'
selection=[json.loads(x) for x in Path(request['clip_list']).read_text().splitlines()]
train={r['clip']:r for r in map(json.loads,(BUS/'asr-data/asr_train.jsonl').read_text().splitlines())}
assert len(selection)==300 and len({r['clip'] for r in selection})==300
for r in selection:assert r=={k:train[r['clip']][k] for k in r} and train[r['clip']]['split']=='ASR_TRAIN'
best=Path('outputs/kaggle/v22b-asr-whisper-small-01/collected/asr-screen/W-PM/best.json')
e4=load(BUS/'asr-final-wpm-epoch4.json')
export=load('outputs/kaggle/v22b-asr-pair-01/collected/asr-eval/W-PM/export.json')
assert load(best)['epoch']==4 and load(best)['train_clips']==4502
# Use the original training script that produced the held-out CER.
root=Path('kaggle/jobs/v22b-asr-whisper-small-01/bundle')
names=['scripts/v22_asr_train.py','src/lifemate/__init__.py','src/lifemate/asr.py','src/lifemate/numerics.py','src/lifemate/run_io.py']
import tempfile,subprocess,sys
with tempfile.TemporaryDirectory() as tmp:
 isolated=Path(tmp)
 for name in names:
  p=isolated/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((root/name).read_bytes())
 subprocess.run([sys.executable,'-I','-c',"import sys;sys.path[:0]=[sys.argv[1]+'/scripts',sys.argv[1]+'/src'];from v22_asr_train import Collator,evaluate;print('Frozen C1 inference imports PASS')",str(isolated)],check=True)
payload={'selection':selection,'selection_sha256':sha(request['clip_list']),'best_sha256':sha(best),'checkpoint_sha256':export['checkpoint_sha256'],'clips_sha256':load(BUS/'asr-data/manifest.json')['clips_sha256'],'sources':{n:base64.b64encode((root/n).read_bytes()).decode() for n in names}}
code="""import base64,hashlib,json,os,subprocess,sys,time
from pathlib import Path
os.environ.update(CUDA_VISIBLE_DEVICES='0',TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='2')
started=time.monotonic()
payload=PAYLOAD_LITERAL
stage=Path('/kaggle/temp/v23b-c1-fit300');stage.mkdir(parents=True,exist_ok=False)
for name,encoded in payload['sources'].items():
 p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(base64.b64decode(encoded))
sys.path[:0]=[str(stage/'scripts'),str(stage/'src')]
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
manifests=[p for p in Path('/kaggle/input').rglob('clips.jsonl') if sha(p)==payload['clips_sha256']]
if not manifests:
 import tarfile
 archives=list(Path('/kaggle/input').rglob('v22-asr-bundle.tar.gz'))
 assert len(archives)==1,'Require one original private train archive'
 unpack=stage/'train-source';unpack.mkdir()
 with tarfile.open(archives[0]) as tar:tar.extractall(unpack,filter='data')
 manifests=[p for p in unpack.rglob('clips.jsonl') if sha(p)==payload['clips_sha256']]
assert len(manifests)==1,'Require one immutable original-train ASR mount'
data=manifests[0].parent
by_clip={r['clip']:r for r in map(json.loads,manifests[0].read_text().splitlines())}
rows=[]
for requested in payload['selection']:
 r=by_clip[requested['clip']]
 assert r['split']=='ASR_TRAIN' and all(r[k]==v for k,v in requested.items())
 assert sha(data/r['audio'])==r['sha256']
 rows.append(r)
receipts=[p for p in Path('/kaggle/input').rglob('best.json') if sha(p)==payload['best_sha256']]
assert len(receipts)==1
checkpoint=receipts[0].parent/'best'
for name,pin in payload['checkpoint_sha256'].items():assert sha(checkpoint/name)==pin
work=Path('/kaggle/working')
with (work/'install.log').open('x') as log:
 subprocess.run([sys.executable,'-m','pip','uninstall','-y','torchao'],stdout=log,stderr=subprocess.STDOUT,check=False)
 subprocess.run([sys.executable,'-m','pip','install','--only-binary=:all:','torch==2.11.0','transformers==5.13.0','accelerate==1.12.0','safetensors==0.8.0','huggingface-hub==1.10.1','tokenizers==0.22.2','numpy==2.1.3'],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
import torch
from transformers import WhisperForConditionalGeneration,WhisperProcessor
assert torch.cuda.is_available()
model=WhisperForConditionalGeneration.from_pretrained(checkpoint,dtype=torch.float32,local_files_only=True).to('cuda')
model.config.use_cache=False
model.generation_config.forced_decoder_ids=None
processor=WhisperProcessor.from_pretrained(checkpoint,local_files_only=True,language='vi',task='transcribe')
from v22_asr_train import Collator,evaluate
collator=Collator(processor,data,False,model.config.decoder_start_token_id,augmentation=False)
metric=evaluate(model,processor,collator,rows,work/'transcripts.jsonl',False,beams=1)
receipt={'status':'COMPLETE','request':'C1-fit300','leak_check':'pass','train_only':True,'optimization_steps':0,'model':'W-PM','epoch':4,'checkpoint_sha256':payload['checkpoint_sha256']['model.safetensors'],'best_sha256':payload['best_sha256'],'selection_sha256':payload['selection_sha256'],'transcripts_sha256':sha(work/'transcripts.jsonl'),'script_sha256':sha(stage/'scripts/v22_asr_train.py'),'dtype':'FP32 parameters;FP16 autocast, identical to ASR_DEV','decode_settings':{'language':'vi','task':'transcribe','num_beams':1,'do_sample':False,'max_new_tokens':256,'return_timestamps':False},'elapsed_seconds':time.monotonic()-started,**metric}
(work/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\\n')
print(json.dumps(receipt),flush=True)
"""
code=code.replace('PAYLOAD_LITERAL',repr(payload));compile(code,'c1-fit300','exec')
job=Path('kaggle/jobs')/JOB;kernel=job/'kernel';kernel.mkdir(parents=True,exist_ok=True)
nb={'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'name':'python3','language':'python','display_name':'Python 3'}},'cells':[{'cell_type':'code','id':'c1-fit300','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(True)}]}
atomic_json(kernel/'notebook.ipynb',nb)
atomic_json(job/'cpu-preflight.json',{'passed':True,'request':'C1-fit300','leak_check':'pass','clips':300,'all_in_ASR_TRAIN':True,'source_code_sha256':sha(root/'scripts/v22_asr_train.py'),'source_epoch':4,'no_optimization':True,'notebook_sha256':sha(kernel/'notebook.ipynb'),'request_sha256':sha(request['clip_list']),'expected_gpu_hours':0.15,'hard_wall_seconds':1800})
print(json.dumps({'job':JOB,'status':'PREPARED','clips':300,'leak_check':'pass','wait_for':'acc20 B1 completion'}))
