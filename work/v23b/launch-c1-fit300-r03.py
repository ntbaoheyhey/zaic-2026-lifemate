"""Run C's approved train-only inference request on the next B account."""
from pathlib import Path
import sys
account=sys.argv[1] if len(sys.argv)>1 else "acc20"
assert account in {"acc18","acc19","acc20"}
from kaggle_common import authenticate,launch,load,sha,atomic_json,BUS,locked,now,metadata
JOB='v23b-c1-fit300-03'
job=Path('kaggle/jobs')/JOB;pre=load(job/'cpu-preflight.json')
assert pre['passed'] and pre['leak_check']=='pass' and pre['notebook_sha256']==sha(job/'kernel/notebook.ipynb')
assert (BUS/'v23B-B1.done').exists()
request=next(r for r in load(BUS/'C2B.json')['gpu_requests'] if r['id']=='C1-fit300')
assert request['leak_check']=='pass'
assert request['status'] in {'REQUESTED','DEFER_REQUESTED_AFTER_TWO_B_ERRORS'}
if request['status']=='DEFER_REQUESTED_AFTER_TWO_B_ERRORS':
    responses=load(BUS/'B2C.json')
    assert responses['requests']['C1b-preproc534-v1']['status']=='READY'
    assert responses['requests']['C5-context-bias534-v1']['status'] in {'RUNNING','READY'}
    assert responses['dataset_proposals']['C1b-train-augmentation-v1']['status']=='RUNNING'
api,owner=authenticate(account)
claims=load('outputs/handoff/kaggle-claims.json')['claims']
source=next(c['kernel_slug'] for c in claims if c['job']=='v22b-asr-whisper-small-01')
datasets=load('kaggle/jobs/v22b-asr-crossfit-wpm-01/kernel/kernel-metadata.json')['dataset_sources']
out=Path('outputs/kaggle')/JOB/'launch';out.mkdir(parents=True,exist_ok=True)
with api.build_kaggle_client() as client:
 assert metadata(client,{'kind':'kernels','ref':source})['isPrivate']
 for dataset in datasets:assert metadata(client,{'kind':'datasets','ref':dataset})['isPrivate']
files,cursor=api.kernels_output(source+'/1',str(out/'source-read'),file_pattern=r'^asr-screen/W-PM/best[.]json$',quiet=True,force=False,page_size=100)
assert not cursor and any(sha(p)==sha('outputs/kaggle/v22b-asr-whisper-small-01/collected/asr-screen/W-PM/best.json') for p in files)
with locked(BUS/'B-NOW.md'):
 p=BUS/'B-NOW.md';s=p.read_text().splitlines();s[8]='B5 intent: C1-fit300 retry3 on '+account+';300 ASR_TRAIN clips;exact e4 original evaluate path;no optimization;leak_check pass.';s[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(s)+'\n')
actual=launch(account,JOB,api,owner,gpu=True,kernels=[source],datasets=datasets,seconds=1800,attempt=3,note='C1-fit300 retry3;frozen Collator call corrected and CPU constructor/evaluate contract verified;verify selected audio hashes before loading; 300 verified ASR_TRAIN clips;original W-PM e4 FP32 parameters/FP16 autocast;unchanged ASR_DEV greedy evaluation;no optimization;leak_check pass;oneGPU process.')
with locked(BUS/'B2C.json'):
 d=load(BUS/'B2C.json');d['updated']=now().isoformat();d.setdefault('requests',{})['C1-fit300']={'status':'RUNNING','job':JOB,'account':account,'kernel_slug':actual,'clips':300,'leak_check':'pass','output':'outputs/handoff/v22/C/c1-fit300-transcripts.jsonl','source':'Original e4 training checkpoint and original ASR_DEV evaluate function, FP32 parameters/FP16 autocast','time':now().isoformat()};atomic_json(BUS/'B2C.json',d)
