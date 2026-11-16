"""Launch C's frozen probe on a freshly checked idle B account."""
import sys
from pathlib import Path
from kaggle_common import authenticate, launch, load, sha, atomic_json, BUS, locked, now, metadata

JOB = 'v23b-c5-context534-01'
account = sys.argv[1] if len(sys.argv)>1 else 'acc20'
assert account in {'acc18','acc19','acc20'}
job = Path('kaggle/jobs')/JOB; pre = load(job/'cpu-preflight.json')
assert pre['passed'] and pre['leak_check']=='pass' and pre['notebook_sha256']==sha(job/'kernel/notebook.ipynb')
assert (BUS/'v23B-B1.done').exists()
request = next(r for r in load(BUS/'C2B.json')['gpu_requests'] if r['id']==pre['request'])
assert request['leak_check']=='pass' and request['commit']==pre['source_commit']
api, owner = authenticate(account)
e4 = load(BUS/'asr-final-wpm-epoch4.json'); source = e4['kernel_slug']
datasets = load('kaggle/jobs/v22b-asr-crossfit-wpm-01/kernel/kernel-metadata.json')['dataset_sources']
out = Path('outputs/kaggle')/JOB/'launch'; out.mkdir(parents=True,exist_ok=True)
with api.build_kaggle_client() as client:
    assert metadata(client,{'kind':'kernels','ref':source})['isPrivate']
    for dataset in datasets:
        assert metadata(client,{'kind':'datasets','ref':dataset})['isPrivate']
files,cursor = api.kernels_output(source+'/1',str(out/'source-read'),file_pattern=r'^asr-eval/W-PM/export[.]json$',quiet=True,force=False,page_size=100)
assert not cursor and any(sha(p)==sha(e4['export_receipt']) for p in files)
with locked(BUS/'B-NOW.md'):
    p=BUS/'B-NOW.md'; s=p.read_text().splitlines()
    s[8]='B5 intent: C5-context534 on '+account+';paired context-bias;selected e4;dev inference only;0.5 GPU-hour cap.'
    s[-1]='Updated: '+now().isoformat(); p.write_text('\n'.join(s)+'\n')
actual=launch(account,JOB,api,owner,gpu=True,kernels=[source],datasets=datasets,seconds=1800,note='C5-context534;paired context-bias and off control;534 ASR_DEV clips;exact e4 FP16 inference export;no optimization or labels;leak_check pass;oneGPU process;halfGPU-hour hard wall.')
with locked(BUS/'B2C.json'):
    d=load(BUS/'B2C.json'); d['updated']=now().isoformat()
    d['requests'][pre['request']].update(status='RUNNING',account=account,kernel_slug=actual,time=now().isoformat())
    atomic_json(BUS/'B2C.json',d)
