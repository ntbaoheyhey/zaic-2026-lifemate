"""Collect only the four authorized v22.3-B jobs; keep tensors on Kaggle."""
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from kaggle_claims import edit_claims
from lifemate.run_io import atomic_json
from autopilot_state import locked
from v22_results import append_results
from v22_asr_score import score

BUS = Path('outputs/handoff/v22')
TRAIN = {'v22b-asr-wpl-continue-01': ('W-PL', 1, 4),
         'v22b-asr-wpm-continue-01': ('W-PM', 4, 6)}
PUBLIC = ['v22b-c1178-wpm-public-p0-01', 'v22b-c1178-wpm-public-p1-01']
CROSSFIT = 'v22b-asr-crossfit-wpm-01'
ALLOWED = set(TRAIN) | set(PUBLIC) | {CROSSFIT}
TERMINAL = {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}
PATTERN = (r'^(public([.](run|traces))?[.]jsonl?|public[.]log|training[.]log|'
           r'install[.]log|continuation-provenance[.]json|wall-result[.]json)$|'
           r'^asr-screen/W-P[LM]/(identity|best|complete|metrics|budget-stop|smoke|'
           r'epoch-[0-9]+-transcripts)[.]jsonl?$|'
           r'^asr-screen/W-P[LM]/(best|latest)/resume[.]json$')

def load(path):
    return json.loads(Path(path).read_text())

def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def measurement(job, model, metric):
    return {'session': 'B', 'time': datetime.datetime.now().astimezone().isoformat(),
            'model': model, 'checkpoint': f'{model}-epoch{metric["epoch"]}',
            'recipe': 'Legacy best weights; user-delegated fresh optimizer; LR1e-5; full resume state retained',
            'epoch': metric['epoch'], 'metric': 'ASR_DEV_CER', 'value': metric['cer'],
            'clips': metric['clips'], 'job': job, 'step': metric['step'], 'skipped': metric['skipped']}

def record_training(job, claim, destination):
    model, original_epoch, target_epoch = TRAIN[job]
    root = destination / 'asr-screen' / model
    if not (root / 'metrics.jsonl').exists():
        return {'status': 'NO_COMPLETED_NEW_EPOCH', 'job': job}
    metrics = [json.loads(line) for line in (root / 'metrics.jsonl').read_text().splitlines()]
    for metric in metrics:
        assert original_epoch < metric['epoch'] <= target_epoch and metric['clips'] == 534
        result = score(Path.home() / 'Downloads/train+public_test', BUS / 'asr-data',
                       root / f'epoch-{metric["epoch"]:02d}-transcripts.jsonl', model, metric['epoch'], job)
        assert abs(result['cer'] - metric['cer']) < 1e-12
        atomic_json(root / f'epoch-{metric["epoch"]:02d}-score.json', result)
    added = append_results(BUS / 'RESULTS.jsonl', [measurement(job, model, m) for m in metrics])
    best = load(root / 'best.json')
    resume = root / 'best/resume.json'
    complete = load(root / 'complete.json') if (root / 'complete.json').exists() else None
    record = {'model': model, 'job': job, 'kernel_slug': claim['kernel_slug'],
              'notebook_version': claim['notebook_version'], 'checkpoint_path': f'asr-screen/{model}/best',
              'epoch': best['epoch'], 'cer': best['cer'], 'best_receipt_sha256': digest(root / 'best.json'),
              'revision': best['revision'], 'best_has_exact_resume_state': resume.exists(),
              'best_resume_receipt_sha256': digest(resume) if resume.exists() else None,
              'completed_new_epochs': [m['epoch'] for m in metrics],
              'target_epoch': target_epoch, 'status': 'COMPLETE' if complete else 'PARTIAL_RETAINED',
              'collected': str(destination), 'weights_downloaded': False,
              'next': 'Saturday paired A152 and public using A eval pool; selection remains public-based'}
    if resume.exists():
        receipt = load(resume)
        record['files_sha256'] = receipt['files_sha256']
        record['resume_epoch'] = receipt['epoch']
        record['resume_cursor'] = receipt['cursor']
    with locked(BUS / 'B2A.json'):
        data = load(BUS / 'B2A.json')
        data['v22_3'].setdefault('overnight_best', {})[model] = record
        atomic_json(BUS / 'B2A.json', data)
    return {'job': job, 'recorded_epochs': len(metrics), 'results_added': added,
            'best_epoch': best['epoch'], 'cer': best['cer'], 'completed': bool(complete)}

def collect(job):
    if job == CROSSFIT:
        import importlib.util
        spec = importlib.util.spec_from_file_location('wpm_crossfit_collection', 'work/v22b/collect-wpm-crossfit.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.collect()
    assert job in ALLOWED
    claim = next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == job)
    assert claim['session'] == 'V22B'
    destination = Path('outputs/kaggle') / job / 'collected'
    saved = destination / 'collection.json'
    if saved.exists():
        return {'job': job, 'status': 'ALREADY_COLLECTED'}
    assert claim['status'] in {'running', 'claimed'}
    folder = Path(load('kaggle/accounts.local.json')[claim['account']]).expanduser()
    os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
    os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi()
    api.authenticate()
    status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    stamp = datetime.datetime.now().astimezone()
    with edit_claims(handoff=str(BUS / 'B-NOW.md')) as document:
        entry = next(c for c in document['claims'] if c['job'] == job)
        entry.update(last_remote_status=status, last_verified_at=stamp.isoformat(),
                     next_status_after=(stamp+datetime.timedelta(minutes=15)).isoformat())
    if status not in TERMINAL:
        return {'job': job, 'status': status}
    privacy = load(destination.parent / 'launch/privacy.json')
    assert privacy['verified_private'] and privacy['group_editor_verified']
    destination.mkdir(parents=True, exist_ok=True)
    files, token, seen = [], None, set()
    while True:
        page, token = api.kernels_output(claim['kernel_slug'] + '/1', str(destination),
            file_pattern=PATTERN, quiet=True, force=False, page_size=100, page_token=token)
        files.extend(Path(p) for p in page)
        if not token:
            break
        assert token not in seen
        seen.add(token)
    assert not any(p.suffix in {'.safetensors', '.pt', '.bin'} for p in files)
    quota = api.quota_view().gpu_quota
    assert quota.time_reserved.total_seconds() == 0
    remaining = (quota.total_time_allowed - quota.time_used).total_seconds() / 3600
    delta = claim['quota_at_claim'] - remaining
    receipt = {'job': job, 'account': claim['account'], 'time': stamp.isoformat(),
               'remote_status': status, 'gpu_hours_actual': delta if delta >= 0 else None,
               'quota_remaining_after': remaining, 'weights_downloaded': False,
               'files_sha256': {str(p.relative_to(destination)): digest(p) for p in files}}
    if job in TRAIN:
        receipt['training'] = record_training(job, claim, destination)
    atomic_json(saved, receipt)
    with edit_claims(handoff=str(BUS / 'B-NOW.md')) as document:
        entry = next(c for c in document['claims'] if c['job'] == job)
        entry.update(status='done', collected_at=stamp.isoformat(), last_remote_status=status,
                     gpu_hours_actual=receipt['gpu_hours_actual'], quota_remaining_after=remaining)
    return {k:v for k,v in receipt.items() if k != 'files_sha256'}

if __name__ == '__main__':
    for job in sys.argv[1:]:
        print(json.dumps(collect(job)), flush=True)
