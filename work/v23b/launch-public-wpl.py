"""Launch the dev-gated W-PL candidate now under v23.1 with unchanged inference."""
import argparse,json,time
from pathlib import Path
from kaggle_common import authenticate,share,launch,load,sha,atomic_json,BUS,locked,now
parser=argparse.ArgumentParser()
parser.add_argument('--account',choices=['acc18','acc19','acc20'],required=True)
args=parser.parse_args()
assert Path('research/lifemate/codex-v23.1.md').exists()
assert now().isoformat() < '2026-11-15T18:00:00+07:00'
assert not (BUS/'v23B-B3.done').exists()
JOB='v23b-c1178-wpl-public-01'
job=Path('kaggle/jobs')/JOB
pre=load(job/'cpu-preflight.json')
assert pre['passed'] and pre['same_llm'] and pre['same_inference_source']
assert pre['notebook_sha256']==sha(job/'kernel/notebook.ipynb')
record=load(BUS/'asr-wpl-inference-candidate.json')
assert record['public_run_gate_pass'] and record['empty']==0
assert record['parameters_conservative']+4411424256<6000000000
api,owner=authenticate(args.account)
dataset=owner+'/'+JOB+'-input'
out=Path('outputs/kaggle')/JOB/'launch';out.mkdir(parents=True,exist_ok=True)
atomic_json(job/'input/dataset-metadata.json',{'id':dataset,'title':'ZAIC26 W-PL public run private inputs','licenses':[{'name':'other'}]})
if not (out/'dataset-create.json').exists():
 assert not (out/'dataset-attempt.json').exists(),'Reconcile dataset creation before retry'
 atomic_json(out/'dataset-attempt.json',{'time':now().isoformat()})
 created=api.dataset_create_new(str(job/'input'),public=False,quiet=True,convert_to_csv=False).to_dict()
 atomic_json(out/'dataset-create.json',created);assert not created.get('error')
for _ in range(60):
 try:ready=json.loads(api.dataset_status(dataset,format='json'))['status']=='ready'
 except Exception as e:
  if getattr(getattr(e,'response',None),'status_code',None)!=403:raise
  ready=False
 if ready:break
 time.sleep(2)
else:raise RuntimeError('Dataset processing pending; preserve existing creation')
share(api,owner,'datasets',dataset,out/'input-privacy.json')
datasets=[dataset]
for i in (0,1):
 meta=load(f'kaggle/jobs/v22b-c1178-wpm-public-p{i}-01/kernel/kernel-metadata.json')
 assert len(meta['dataset_sources'])==1
 datasets.extend(meta['dataset_sources'])
claims=load('outputs/handoff/kaggle-claims.json')['claims']
llm=next(c['kernel_slug'] for c in claims if c['job']=='v21-c2-seg05')
from share_records import metadata
with api.build_kaggle_client() as client:
 for ref in datasets:assert metadata(client,{'kind':'datasets','ref':ref})['isPrivate']
 assert metadata(client,{'kind':'kernels','ref':llm})['isPrivate']
 assert metadata(client,{'kind':'kernels','ref':record['kernel_slug']})['isPrivate']
# Actual small reads verify access from the target account without downloading tensors/audio.
source=out/'source-read';source.mkdir(exist_ok=True)
files,cursor=api.kernels_output(llm+'/1',str(source/'llm'),file_pattern=r'^fit/adapter/adapter_config[.]json$',quiet=True,force=False,page_size=100)
assert not cursor and files
files,cursor=api.kernels_output(record['kernel_slug']+'/1',str(source/'asr'),file_pattern=r'^asr-eval/W-PL/config[.]json$',quiet=True,force=False,page_size=100)
configs=[p for p in files if Path(p).as_posix().endswith('/asr-eval/W-PL/config.json')]
assert not cursor and len(configs)==1 and sha(configs[0])==record['files_sha256']['config.json']
for i,ref in enumerate(datasets[1:]):
 api.dataset_download_file(ref,'public-worker.py',path=source/f'input{i}',quiet=True,unzip=True)
 assert sha(source/f'input{i}/public-worker.py')==pre['source_worker_sha256']
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';lines=p.read_text().splitlines()
 lines[6]='B3 intent: launch '+JOB+' on '+args.account+'; two GPUs/two317-sample shards;50s;8physicalGPU-h cap.'
 lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
actual=launch(args.account,JOB,api,owner,gpu=True,attempt=1,kernels=[llm,record['kernel_slug']],datasets=datasets,seconds=14400,note='B3 C1178 alpha1 + W-PL e4; exact45.98 inference source;dev gate5.517241%;total5.954729216B; p0/p1 each317 samples,oneGPU/process;50s;8physicalGPU-h cap;inference only;no labels/final states.')
with locked(BUS/'B2A.json'):
 d=load(BUS/'B2A.json');d['asr_wpl_public']={'status':'RUNNING','job':JOB,'account':args.account,'kernel_slug':actual,'time':now().isoformat(),'samples':634,'watchdog_seconds':50,'same_llm':'C2-c1178 alpha1','source_equality_preflight':str(job/'cpu-preflight.json'),'candidate':str(BUS/'asr-wpl-inference-candidate.json'),'adoption_threshold':round(d['asr_final']['public_score']+0.3,8)};d['updated']=now().isoformat();atomic_json(BUS/'B2A.json',d)
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines[6]='B3 RUNNING: '+JOB+' '+args.account+';p0+p1 twoGPUs;50s;collect within30min;public threshold current-best+0.30.';lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
