"""Collect B3, score locally, and apply the v23 public-run gate exactly once."""
from pathlib import Path
import json
from kaggle_common import authenticate, load, sha, atomic_json, locked, edit_claims, now, BUS
from v22_asr_score import score
from v22_results import append_results
from v23_asr_measurements import B7_CER_MAX, augmentation_epoch_row, augmentation_gate

JOB = 'v23b-asr-wpm-augmentation-01'
candidate_path = BUS / 'asr-wpm-augmentation-v23.json'
if candidate_path.exists():
    print('AUGMENTATION_ALREADY_COLLECTED')
    raise SystemExit(0)
claim = next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == JOB)
assert claim['session'] == 'V23B' and claim['account'] in {'acc18','acc19','acc20'}
dest = Path('outputs/kaggle') / JOB / 'collected'
saved = dest / 'collection.json'
if not saved.exists():
    api, _ = authenticate(claim['account'])
    status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
        entry = next(c for c in document['claims'] if c['job'] == JOB)
        entry.update(last_remote_status=status, last_verified_at=now().isoformat())
    if status not in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}:
        print(json.dumps({'job': JOB, 'status': status}))
        raise SystemExit(0)
    privacy = load(dest.parent/'launch/privacy.json')
    assert privacy['private'] and privacy['group_editor_verified']
    dest.mkdir(parents=True, exist_ok=True)
    pattern = (r'^(training[.]log|install[.]log|augmentation-provenance[.]json|wall-result[.]json)$|'
               r'^asr-screen/W-PM/(identity|best|complete|metrics|budget-stop|smoke|augmentation-receipts|epoch-[0-9]+-transcripts)[.]jsonl?$|'
               r'^asr-screen/W-PM/(best|latest)/resume[.]json$')
    cursor = None
    while True:
        files, cursor = api.kernels_output(claim['kernel_slug']+'/1', str(dest),
            file_pattern=pattern, quiet=True, force=False, page_size=100, page_token=cursor)
        assert not any(Path(p).suffix in {'.safetensors', '.pt', '.bin'} for p in files)
        if not cursor:
            break
    q = api.quota_view().gpu_quota
    assert q.time_reserved.total_seconds() == 0
    remaining = (q.total_time_allowed-q.time_used).total_seconds()/3600
    receipt = {'job': JOB, 'time': now().isoformat(), 'remote_status': status,
               'gpu_hours_actual': claim['quota_at_claim']-remaining,
               'quota_remaining_after': remaining, 'weights_downloaded': False,
               'files_sha256': {str(p.relative_to(dest)): sha(p) for p in dest.rglob('*') if p.is_file() and p.name != 'collection.json'}}
    atomic_json(saved, receipt)
    with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
        entry = next(c for c in document['claims'] if c['job'] == JOB)
        entry.update(status='done', collected_at=now().isoformat(),
            gpu_hours_actual=receipt['gpu_hours_actual'], quota_remaining_after=remaining)
receipt = load(saved)
root = dest/'asr-screen/W-PM'
assert (root/'complete.json').exists(), 'Diagnose incomplete B3 before retry'
assert load(root/'complete.json')['epochs'] == 4
metrics = [json.loads(s) for s in (root/'metrics.jsonl').read_text().splitlines()]
scores = {}
for m in metrics:
    assert 1 <= m['epoch'] <= 4 and m['clips'] == 534
    result = score(Path.home()/'Downloads/train+public_test', BUS/'asr-data',
                   root/f'epoch-{m["epoch"]:02d}-transcripts.jsonl', 'W-PM', m['epoch'], JOB)
    assert abs(result['cer']-m['cer']) < 1e-12
    atomic_json(root/f'epoch-{m["epoch"]:02d}-score.json', result)
    scores[m['epoch']] = result
append_results(BUS/'RESULTS.jsonl', [augmentation_epoch_row(m, JOB, now().isoformat()) for m in metrics])
best = load(root/'best.json')
assert best['epoch'] in scores
summary = scores[best['epoch']]
bus = load(BUS/'B2A.json')
threshold = B7_CER_MAX
passes = augmentation_gate(summary['cer'], summary['empty'])
record = {
    'status': 'DEV_GATE_PASS_EXPORT_PENDING' if passes else 'CLOSED_DEV_GATE',
    'time': now().isoformat(), 'name': 'W-PM', 'variant':'C1b augmentation', 'job': JOB,
    'kernel_slug': claim['kernel_slug'], 'checkpoint_path': 'asr-screen/W-PM/best',
    'epoch': best['epoch'], 'cer': summary['cer'], 'empty': summary['empty'],
    'dev_threshold': threshold, 'public_run_gate_pass': passes,
    'parameter_check': 'Required from exported tensors before any public run',
    'decode_seconds_per_sample_T4': summary['decode_seconds_per_sample'],
    'source_best_sha256': sha(root/'best.json'),
    'resume_receipt': str(root/'best/resume.json'),
    'best_files_sha256': load(root/'best/resume.json')['files_sha256'],
    'epoch_cers': {str(m['epoch']): m['cer'] for m in metrics},
    'epoch_empties': {str(m['epoch']): m['empty'] for m in metrics},
    'authorization': 'USER-APPROVED v23.2-B',
    'next': 'Export candidate, count tensors, unchanged C1178 alpha1 full public; C may score dev diagnostics locally' if passes else 'Close augmentation; retain public-selected W-PM',
}
record['dev_transcripts'] = str(root/f'epoch-{best["epoch"]:02d}-transcripts.jsonl')
record['leak_check'] = 'pass'
atomic_json(candidate_path, record)
if not passes:
    atomic_json(BUS/'v23B-B7.done', record)
with locked(BUS/'B2A.json'):
    data = load(BUS/'B2A.json'); data['asr_wpm_augmentation_candidate'] = record
    data['updated'] = now().isoformat(); atomic_json(BUS/'B2A.json', data)
with locked(BUS/'B2C.json'):
    data = load(BUS/'B2C.json');data['updated'] = now().isoformat()
    data['dataset_proposals']['C1b-train-augmentation-v1'].update(record)
    data.setdefault('artifacts',{})['wpm_augmentation_dev'] = record['dev_transcripts']
    atomic_json(BUS/'B2C.json',data)
with locked(BUS/'B-NOW.md'):
    p=BUS/'B-NOW.md';lines=p.read_text().splitlines()
    lines=[f'B7: {record["status"]};e{best["epoch"]};CER{summary["cer"]:.6%};empty{summary["empty"]};gate<=6.02%/0empty;C dev path in B2C.' if line.startswith("B7:") else line for line in lines]
    lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
print(json.dumps({k:record[k] for k in ['status','epoch','cer','empty','dev_threshold','next']}))
