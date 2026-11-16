"""Start one approved held-out augmentation arm on a genuinely free B account."""
import datetime
import sys
from pathlib import Path
from kaggle_common import BUS, authenticate, atomic_json, launch, load, locked, metadata, now, sha

JOB='v23b-asr-wpm-augmentation-01'
account=sys.argv[1]
assert account in {'acc18','acc19','acc20'}
job=Path('kaggle/jobs')/JOB
pre=load(job/'cpu-preflight.json')
assert pre['passed'] and pre['leak_check']=='pass' and pre['notebook_sha256']==sha(job/'kernel/notebook.ipynb')
assert pre['original_pretrained_initialization'] and pre['train_clips']==4502 and pre['dev_clips']==534
assert not pre['public_training_audio'] and not pre['dev_training_audio'] and pre['epochs']==4
request=next(r for r in load(BUS/'C2B.json')['dataset_proposals'] if r['id']==pre['request'])
assert request['leak_check']=='pass' and request['commit']==pre['C_commit']
assert now()+datetime.timedelta(hours=10)<datetime.datetime.fromisoformat('2026-11-15T18:00:00+07:00')
if account in {'acc19','acc20'} and now()<datetime.datetime.fromisoformat('2026-11-14T07:05:00+07:00'):
    assert now()+datetime.timedelta(hours=6)<datetime.datetime.fromisoformat('2026-11-14T07:00:00+07:00')
assert (BUS/'v23B-B1.done').exists()
api,owner=authenticate(account)
datasets=load('kaggle/jobs/v22b-asr-crossfit-wpm-01/kernel/kernel-metadata.json')['dataset_sources']
with api.build_kaggle_client() as client:
    for dataset in datasets:
        assert metadata(client,{'kind':'datasets','ref':dataset})['isPrivate']
with locked(BUS/'B-NOW.md'):
    p=BUS/'B-NOW.md';lines=p.read_text().splitlines()
    lines[8]='B5 intent: W-PM augmentation on '+account+';original base;4502 train/534 raw dev;4epochs;6h wall;public gate unchanged.'
    lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
actual=launch(account,JOB,api,owner,gpu=True,kernels=[],datasets=datasets,seconds=21600,
    note='C1b accepted original-pretrained W-PM augmentation;ASR_TRAIN4502 only;raw ASR_DEV534;4epochs;LR2e-5;effbatch16;dedicated RNG exact resume;oneGPU process;6h wall;leak_check pass;no public or dev training audio.')
with locked(BUS/'B2C.json'):
    data=load(BUS/'B2C.json');data['updated']=now().isoformat()
    data['dataset_proposals'][pre['request']].update(status='RUNNING',job=JOB,account=account,
        kernel_slug=actual,time=now().isoformat(),launch='Original-pretrained four-epoch fit running; first smoke after600s')
    atomic_json(BUS/'B2C.json',data)
