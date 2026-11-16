"""Launch the dev-gated W-PM candidate now under v23.1 with unchanged inference."""
import argparse,json,time
from pathlib import Path
from kaggle_common import authenticate,share,launch,load,sha,atomic_json,BUS,locked,now
parser=argparse.ArgumentParser()
parser.add_argument('--account',choices=['acc18','acc19','acc20'],required=True)
parser.add_argument('--all-train',choices=['plain','augmented','wpl'])
args=parser.parse_args()
assert Path('research/lifemate/codex-v23.2-B.md').exists()
assert now().isoformat() < '2026-11-15T18:00:00+07:00'
if args.all_train:
 train_job=load('outputs/handoff/v22/B2A.json')['asr_wpl_all_candidate']['job'] if args.all_train=='wpl' else ('v23b-asr-all-wpm-aug-01' if args.all_train=='augmented' else 'v23b-asr-all-wpm-01')
 if args.all_train=='wpl': assert train_job in [f'v23b-wpl-all-export-{i:02d}' for i in (1,2,3)]
 JOB='v23b-c1178-wpl-all-public-01' if args.all_train=='wpl' else ('v23b-c1178-wpm-all-aug-public-01' if args.all_train=='augmented' else 'v23b-c1178-wpm-all-public-01')
 candidate_path=BUS/(train_job+'-inference-candidate.json')
 bus_key='asr_wpl_all_public' if args.all_train=='wpl' else ('asr_aug_public' if args.all_train=='augmented' else 'asr_all_public')
 done=BUS/('v23B-B8.done' if args.all_train=='wpl' else ('B7-all-public-ready.json' if args.all_train=='augmented' else 'v23B-B4.done'))
 label='B8:' if args.all_train=='wpl' else ('B7:' if args.all_train=='augmented' else 'B4:')
else:
 JOB='v23b-c1178-wpm-aug-public-01'
 candidate_path=BUS/'asr-wpm-aug-inference-candidate.json'
 bus_key='asr_aug_dev_public';done=BUS/'B7-dev-public-ready.json';label='B7:'
assert not done.exists()
job=Path('kaggle/jobs')/JOB
pre=load(job/'cpu-preflight.json')
assert pre['passed'] and pre['same_llm'] and pre['same_inference_source']
assert pre['notebook_sha256']==sha(job/'kernel/notebook.ipynb')
record=load(candidate_path)
assert record['public_run_gate_pass'] and record['empty']==0
assert pre['candidate_path']==str(candidate_path) and pre['new_asr_sha256']==record['sha256']
assert pre.get('all_train')==args.all_train
if args.all_train:
 assert record['job']==train_job and record['train_clips']==5036 and record['public20_sanity']=='PASS'
 assert record['source_type']=='private_dataset' and record['public_audio_used_for_training'] is False
else:
 assert record['cer']<=0.0602
assert record['parameters_conservative']+4411424256<6000000000
api,owner=authenticate(args.account)
dataset=owner+'/'+JOB+'-input'
out=Path('outputs/kaggle')/JOB/'launch';out.mkdir(parents=True,exist_ok=True)
atomic_json(job/'input/dataset-metadata.json',{'id':dataset,'title':'ZAIC26 W-PM public run private inputs','licenses':[{'name':'other'}]})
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
kernels=[llm]
if args.all_train:datasets.append(record['dataset_slug'])
else:kernels.append(record['kernel_slug'])
from share_records import metadata
with api.build_kaggle_client() as client:
 for ref in datasets:assert metadata(client,{'kind':'datasets','ref':ref})['isPrivate']
 assert metadata(client,{'kind':'kernels','ref':llm})['isPrivate']
 if not args.all_train:assert metadata(client,{'kind':'kernels','ref':record['kernel_slug']})['isPrivate']
# Actual small reads verify access from the target account without downloading tensors/audio.
source=out/'source-read';source.mkdir(exist_ok=True)
files,cursor=api.kernels_output(llm+'/1',str(source/'llm'),file_pattern=r'^fit/adapter/adapter_config[.]json$',quiet=True,force=False,page_size=100)
assert not cursor and files
if args.all_train:
 api.dataset_download_file(record['dataset_slug'],'config.json',path=source/'asr',quiet=True,unzip=True)
 assert sha(source/'asr/config.json')==record['files_sha256']['config.json']
else:
 files,cursor=api.kernels_output(record['kernel_slug']+'/1',str(source/'asr'),file_pattern=r'^asr-eval/W-PM/config[.]json$',quiet=True,force=False,page_size=100)
 configs=[p for p in files if Path(p).as_posix().endswith('/asr-eval/W-PM/config.json')]
 assert not cursor and len(configs)==1 and sha(configs[0])==record['files_sha256']['config.json']
for i,ref in enumerate(datasets[1:3]):
 api.dataset_download_file(ref,'public-worker.py',path=source/f'input{i}',quiet=True,unzip=True)
 assert sha(source/f'input{i}/public-worker.py')==pre['source_worker_sha256']
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';lines=p.read_text().splitlines()
 lines=[(label+' launch '+JOB+' on '+args.account+';two317-sample shards;50s;8physicalGPU-h cap.') if (line.startswith(label) or (args.all_train=='wpl' and line.startswith('B8 '))) else line for line in lines]
 lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
actual=launch(args.account,JOB,api,owner,gpu=True,attempt=1,kernels=kernels,datasets=datasets,seconds=14400,note=f'{label} C1178 alpha1 + {record["name"]} epoch{record["epoch"]}, all_train={args.all_train}; exact45.98 inference source;candidate eligibility verified;total<6B;p0/p1 each317;oneGPU/process;50s;8physicalGPU-h cap;inference only;no labels/final states.')
with locked(BUS/'B2A.json'):
 d=load(BUS/'B2A.json');d[bus_key]={'status':'RUNNING','job':JOB,'account':args.account,'kernel_slug':actual,'time':now().isoformat(),'samples':634,'watchdog_seconds':50,'same_llm':'C2-c1178 alpha1','source_equality_preflight':str(job/'cpu-preflight.json'),'candidate':str(candidate_path),'adoption_threshold':round(d['asr_final']['public_score']+0.3,8)};d['updated']=now().isoformat();atomic_json(BUS/'B2A.json',d)
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines=[(label+' public RUNNING '+JOB+' '+args.account+';50s;collect within30min;adopt at current-best+0.30.') if (line.startswith(label) or (args.all_train=='wpl' and line.startswith('B8 '))) else line for line in lines];lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
