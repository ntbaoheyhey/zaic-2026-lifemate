"""Collect only B8 inference metadata and public20 sanity; preserve remote tensors."""
import argparse
import json
from pathlib import Path
from kaggle_common import BUS,authenticate,atomic_json,edit_claims,load,locked,now,sha,quota_usage
from v24_asr_low_lr_export import completed_selection

parser=argparse.ArgumentParser()
parser.add_argument('--job',choices=[f'v24b-wpl-low-lr-export-{i:02d}' for i in (1,2,3)],default='v24b-wpl-low-lr-export-01')
JOB=parser.parse_args().job
record_path=BUS/(JOB+'-collected.json')
if record_path.exists():
 print('B8_EXPORT_ALREADY_COLLECTED');raise SystemExit
claims=[c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==JOB]
if not claims:
 print('B8_EXPORT_NOT_LAUNCHED');raise SystemExit
claim=claims[0];assert claim['session']=='V24B'
pre=load(Path('kaggle/jobs')/JOB/'cpu-preflight.json')
dest=Path('outputs/kaggle')/JOB/'collected';saved=dest/'collection.json'
if not saved.exists():
 api,_=authenticate(claim['account'])
 status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
 if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
  print(json.dumps({'job':JOB,'status':status}));raise SystemExit
 privacy=load(dest.parent/'launch/privacy.json');assert privacy['private'] and privacy['group_editor_verified']
 dest.mkdir(parents=True,exist_ok=True)
 pattern=r'^asr-followup/export/[^/]+[.](json|txt|jinja|md)$|^asr-followup/public-sanity/(sanity[.]json|transcripts[.]jsonl)$|^asr-followup/recipe[.]json$|^install[.]log$'
 cursor=None
 while True:
  files,cursor=api.kernels_output(claim['kernel_slug']+'/1',str(dest),file_pattern=pattern,quiet=True,force=False,page_size=100,page_token=cursor)
  assert not any(Path(p).suffix in {'.safetensors','.pt','.bin'} for p in files)
  if not cursor:break
 q=api.quota_view().gpu_quota
 remaining=(q.total_time_allowed-q.time_used).total_seconds()/3600
 live_claim=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==JOB)
 usage=quota_usage(live_claim,remaining)
 receipt={'job':JOB,'time':now().isoformat(),'remote_status':status,**usage,'quota_remaining_after':remaining,'weights_downloaded':False,'files_sha256':{str(p.relative_to(dest)):sha(p) for p in dest.rglob('*') if p.is_file() and p.name!='collection.json'}}
 atomic_json(saved,receipt)
 with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
  c=next(c for c in document['claims'] if c['job']==JOB);c.update(status='done',last_remote_status=status,collected_at=receipt['time'],gpu_hours_actual=receipt['gpu_hours_actual'],quota_remaining_after=remaining)
assert load(saved)['remote_status']=='COMPLETE','Diagnose retained export logs before retry'
root=dest/'asr-followup'
plan=load(root/'recipe.json')
assert plan['source_job']==pre['source_job'] and plan['source_sha256']==pre['source_sha256']
train=Path('outputs/kaggle')/plan['source_job']/'collected/wpl-low-lr'
selection=completed_selection(train.parent,plan['train_plan'],plan['pilot'],plan['eligibility'])
assert selection==plan['recipe']==pre['recipe']
export_path=root/'export/export.json';export=load(export_path)
assert export['epochs']==6 and export['decision_sha256']==selection['decision_sha256']
assert export['parameters_conservative']+4411424256<6000000000
for name,pin in export['training_receipts_sha256'].items():assert sha(train/(name+'.json'))==pin
for name,pin in export['files_sha256'].items():
 if not name.endswith('.safetensors'):assert sha(root/'export'/name)==pin
sanity_path=root/'public-sanity/sanity.json';sanity=load(sanity_path)
transcripts=root/'public-sanity/transcripts.jsonl'
assert sanity['export_sha256']==sha(export_path) and sanity['transcripts_sha256']==sha(transcripts)
assert sanity['public_input_sha256']==plan['public_sanity_manifest_sha256']
rows=[json.loads(line) for line in transcripts.read_text().splitlines()]
assert sanity['clips']==len(rows)==20 and sanity['empty']==0
assert all(isinstance(row['text'],str) and row['text'].strip() for row in rows)
best=load(train/'best.json')
record={**export,'status':'PUBLIC20_LANGUAGE_AND_TIMING_REVIEW_PENDING','job':JOB,
        'training_job':plan['source_job'],'kernel_slug':claim['kernel_slug'],'epoch':6,'recipe':selection,
        'cer':best['cer'],'heldout':False,'empty':best['empty'],
        'decode_seconds_per_sample_T4':best['decode_seconds_per_sample'],'variant':'all-clips W-PL lowLR e6',
        'sha256':export['files_sha256']['model.safetensors'],'export_receipt':str(export_path),
        'export_receipt_sha256':sha(export_path),'metadata_path':str(export_path.parent),
        'public20_sanity':str(sanity_path),'public20_transcripts':str(transcripts),
        'source_type':'private_kernel_output','model_path':'asr-followup/export',
        'train_clips':5036,'public_audio_used_for_training':False,'weights_downloaded':False,
        'time':now().isoformat(),'asr_final_changed':False}
atomic_json(record_path,record)
with locked(BUS/'B2A.json'):
 p=BUS/'B2A.json';d=load(p);d['wpl_low_lr_candidate']=record;d['updated']=record['time'];atomic_json(p,d)
print(json.dumps({k:record[k] for k in ('job','status','epoch','cer','empty','sha256')}))
