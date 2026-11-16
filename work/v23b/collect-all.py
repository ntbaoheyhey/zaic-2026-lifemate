"""Collect a completed v23 all-clips ASR fit; keep all tensors on Kaggle."""
import argparse
import json
from pathlib import Path

from kaggle_common import BUS, authenticate, atomic_json, edit_claims, load, locked, now, sha
from v22_asr_export import validate_final
from v22_results import append_results

parser = argparse.ArgumentParser()
parser.add_argument('--job', choices=['v23b-asr-all-wpm-01', 'v23b-asr-all-wpm-aug-01'], required=True)
args = parser.parse_args()
job = args.job
if (BUS/(job+'-collected.json')).exists():
    print('ALL_TRAIN_ALREADY_COLLECTED'); raise SystemExit(0)
claims = load('outputs/handoff/kaggle-claims.json')['claims']
matches = [c for c in claims if c['job'] == job]
if not matches:
    print('ALL_TRAIN_NOT_LAUNCHED'); raise SystemExit(0)
claim = matches[0]
assert claim['session'] == 'V23B'
pre = load(Path('kaggle/jobs')/job/'preflight.json')
recipe = pre['recipe']
augmented = bool(recipe.get('augmentation_profile'))
key = 'asr_aug_candidate' if augmented else 'asr_all_candidate'
dest = Path('outputs/kaggle')/job/'collected'
saved = dest/'collection.json'
if not saved.exists():
    api, _ = authenticate(claim['account'])
    status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
        c = next(c for c in document['claims'] if c['job'] == job)
        c.update(last_remote_status=status, last_verified_at=now().isoformat())
    if status not in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}:
        print(json.dumps({'job':job,'status':status})); raise SystemExit(0)
    privacy = load(dest.parent/'launch/privacy.json')
    assert privacy['private'] and privacy['group_editor_verified']
    dest.mkdir(parents=True, exist_ok=True)
    pattern = (r'^(asr-followup/(recipe|processes)[.]json|'
               r'asr-followup/(final|final-six)/(identity|best|complete|metrics|budget-stop|smoke|augmentation-receipts|epoch-[0-9]+-transcripts)[.]jsonl?|'
               r'asr-followup/(final|final-six)/(best|latest)/resume[.]json|'
               r'asr-followup/[^/]+[.]log|asr-followup/export/[^/]+[.](json|jinja|txt|md)|'
               r'asr-followup/public-sanity/[^/]+[.]jsonl?|wall-result[.]json|install[.]log)$')
    cursor = None
    while True:
        files, cursor = api.kernels_output(claim['kernel_slug']+'/1', str(dest),
            file_pattern=pattern, force=False, quiet=True, page_size=100, page_token=cursor)
        assert not any(Path(p).suffix in {'.pt', '.safetensors', '.bin'} for p in files)
        if not cursor: break
    q = api.quota_view().gpu_quota
    assert q.time_reserved.total_seconds() == 0
    remaining = (q.total_time_allowed-q.time_used).total_seconds()/3600
    actual = claim['quota_at_claim']-remaining
    assert actual >= 0
    receipt = {'job':job,'time':now().isoformat(),'remote_status':status,
        'gpu_hours_actual':actual,'physical_gpu_hours_actual':actual,'weights_downloaded':False,
        'quota_remaining_after':remaining,
        'files_sha256':{str(p.relative_to(dest)):sha(p) for p in dest.rglob('*') if p.is_file() and p.name != 'collection.json'}}
    atomic_json(saved, receipt)
    with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
        c = next(c for c in document['claims'] if c['job'] == job)
        c.update(status='done',collected_at=receipt['time'],gpu_hours_actual=actual,
                 physical_gpu_hours_actual=actual,quota_remaining_after=remaining)
receipt = load(saved)
assert receipt['remote_status'] == 'COMPLETE', 'Diagnose failure from retained metadata and logs'
root = dest/'asr-followup'
assert load(root/'recipe.json')['recipe'] == recipe
final = root/('final-six' if recipe['epochs'] == 6 else 'final')
identity, complete, best = (load(final/(name+'.json')) for name in ('identity','complete','best'))
validate_final(identity, complete, best, recipe)
export_path = root/'export/export.json'
export = load(export_path)
assert export['epochs'] == recipe['epochs'] and export['decision_sha256'] == recipe['decision_sha256']
assert export['parameters_conservative']+4411424256 < 6000000000
for name, pin in export['training_receipts_sha256'].items():
    assert sha(final/(name+'.json')) == pin
for name, pin in export['files_sha256'].items():
    if name.endswith('.safetensors'): continue
    assert sha(root/'export'/name) == pin
sanity = load(root/'public-sanity/sanity.json')
transcripts = root/'public-sanity/transcripts.jsonl'
assert sanity['export_sha256'] == sha(export_path)
assert sanity['public_input_sha256'] == load(root/'recipe.json')['public_sanity_manifest_sha256']
assert sanity['transcripts_sha256'] == sha(transcripts)
rows = [json.loads(line) for line in transcripts.read_text().splitlines()]
assert sanity['clips'] == len(rows) == 20 and sanity['empty'] == 0
assert all(isinstance(r['text'],str) and r['text'].strip() for r in rows)
stamp = now().isoformat()
record = {**export,'status':'PUBLIC20_LANGUAGE_AND_TIMING_REVIEW_PENDING','job':job,
    'kernel_slug':claim['kernel_slug'],'epoch':recipe['epochs'],'recipe':recipe,
    'cer':best['cer'],'heldout':False,'empty':best['empty'],
    'decode_seconds_per_sample_T4':best['decode_seconds_per_sample'],
    'variant':'C1b augmentation' if augmented else 'plain all-clips',
    'sha256':export['files_sha256']['model.safetensors'],'export_receipt':str(export_path),
    'export_receipt_sha256':sha(export_path),'metadata_path':str(export_path.parent),
    'public20_sanity':str(root/'public-sanity/sanity.json'),'public20_transcripts':str(transcripts),
    'source_type':'private_kernel_output','model_path':'asr-followup/export',
    'train_clips':5036,'public_audio_used_for_training':False,'weights_downloaded':False,
    'time':stamp,'asr_final_changed':False}
atomic_json(BUS/(job+'-collected.json'),record)
append_results(BUS/'RESULTS.jsonl',[{
    'session':'B','time':stamp,'model':'W-PM','checkpoint':job+'-epoch'+str(recipe['epochs']),
    'recipe':'Original pretrained all5036 clips; public-selected schedule; '+record['variant'],
    'epoch':recipe['epochs'],'metric':'ASR_ALL_SEEN_DEV_CER','value':best['cer'],
    'empty':best['empty'],'clips':534,'job':job,'heldout':False,
    'public20_empty':0,'public20_decode_seconds_per_clip':sanity['decode_seconds_per_clip']}])
with locked(BUS/'B2A.json'):
    data=load(BUS/'B2A.json')
    if data.get(key,{}).get('status') not in {'READY_FOR_PUBLIC','READY_AWAIT_USER_SCORE','PUBLIC_SELECTED'}:
        data[key]=record;data['updated']=stamp;atomic_json(BUS/'B2A.json',data)
with locked(BUS/'B-NOW.md'):
    p=BUS/'B-NOW.md';lines=p.read_text().splitlines()
    lines=[f'B4: {job} collected;public20 nonempty;review Vietnamese/timing then private dataset and F5-c1646 alpha1 public.' if x.startswith('B4') else x for x in lines]
    lines[-1]='Updated: '+stamp;p.write_text('\n'.join(lines)+'\n')
print(json.dumps({'job':job,'status':record['status'],'epoch':record['epoch'],
    'seen_dev_cer':best['cer'],'public20_empty':0,'transcripts':str(transcripts),
    'T4_seconds_per_clip':sanity['decode_seconds_per_clip']}))
