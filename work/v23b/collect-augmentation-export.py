"""Collect the gated W-PM inference export metadata without local tensors."""
import json
from pathlib import Path

from kaggle_common import BUS, authenticate, atomic_json, edit_claims, load, locked, now, sha

JOB='v23b-wpm-aug-export-01'
matches=[c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==JOB]
if not matches:
    print('AUGMENTATION_EXPORT_NOT_LAUNCHED');raise SystemExit(0)
claim=matches[0]
assert claim['session']=='V23B' and claim['gpu_enabled'] is False
dest=Path('outputs/kaggle')/JOB/'collected'; saved=dest/'collection.json'
if not saved.exists():
    api,_=authenticate(claim['account'])
    status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
        c=next(c for c in document['claims'] if c['job']==JOB);c.update(last_verified_at=now().isoformat(),last_remote_status=status)
    if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
        print(json.dumps({'job':JOB,'status':status}));raise SystemExit(0)
    dest.mkdir(parents=True,exist_ok=True)
    cursor=None
    while True:
        files,cursor=api.kernels_output(claim['kernel_slug']+'/1',str(dest),file_pattern=r'^(asr-eval/W-PM/[^/]+[.]json|install[.]log)$',quiet=True,force=False,page_size=100,page_token=cursor)
        if not cursor:break
    privacy=load(dest.parent/'launch/privacy.json');assert privacy['private'] and privacy['group_editor_verified']
    receipt={'job':JOB,'time':now().isoformat(),'remote_status':status,'weights_downloaded':False,'gpu_hours_actual':0,'files_sha256':{str(p.relative_to(dest)):sha(p) for p in dest.rglob('*') if p.is_file() and p.name!='collection.json'}}
    atomic_json(saved,receipt)
    with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
        c=next(c for c in document['claims'] if c['job']==JOB);c.update(status='done',collected_at=receipt['time'],gpu_hours_actual=0)
receipt=load(saved)
assert receipt['remote_status']=='COMPLETE','Diagnose export failure before a new attempt'
path=dest/'asr-eval/W-PM/export.json';export=load(path)
summary=load(BUS/'asr-wpm-augmentation-v23.json')
assert export['source_best_sha256']==summary['source_best_sha256']
assert export['epoch']==summary['epoch'] and abs(export['cer']-summary['cer'])<1e-12
assert export['parameters_conservative']+4411424256<6000000000
assert export['licence']=='bsd-3-clause' and export['revision_published_before']<'2026-10-26'
record={**summary,**export,'status':'READY_FOR_PUBLIC','source_type':'private_kernel_output','kernel_slug':claim['kernel_slug'],'kaggle_slug':claim['kernel_slug'],'kernel_output_version':claim['kernel_slug']+'/1','notebook_version':1,'export_job':JOB,'export_receipt':str(path),'export_receipt_sha256':sha(path),'metadata_path':str(path.parent),'model_path':'asr-eval/W-PM','model_subdirectory':'asr-eval/W-PM','sha256':export['files_sha256']['model.safetensors'],'params':export['parameters_conservative'],'time':now().isoformat(),'earliest_public_start':now().isoformat(),'next':'Unchanged C2-c1178 alpha1 full public immediately after the dev gate; promotion only current public best plus0.30'}
atomic_json(BUS/'asr-wpm-aug-inference-candidate.json',record)
with locked(BUS/'B2A.json'):
    data=load(BUS/'B2A.json');data['asr_aug_dev_candidate']=record;data['updated']=now().isoformat();atomic_json(BUS/'B2A.json',data)
print(json.dumps({'status':record['status'],'epoch':record['epoch'],'params':record['params'],'conservative_total':export['parameters_conservative']+4411424256,'sha256':record['sha256']}))
