"""Collect the v22.5 crossfit and publish all train-only transcripts once."""
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from autopilot_state import locked
from kaggle_claims import edit_claims
from lifemate.run_io import atomic_json
from v22_asr_crossfit import collect as assemble
from v22_results import append_results

JOB = 'v22b-asr-crossfit-wpm-01'
BUS = Path('outputs/handoff/v22')
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
now = lambda: datetime.datetime.now().astimezone()
TERMINAL = {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}

def publish(receipt, claim):
    done = BUS / 'B4-wpm.done'
    if done.exists():
        result = load(done)
        assert sha(result['path']) == result['transcripts_sha256']
        return {'job': JOB, 'status': 'READY', 'cer': result['cer'], 'empty': result['empty']}
    folder = Path('outputs/kaggle') / JOB / 'collected/asr-followup'
    recipe = load(BUS / 'asr-followup-wpm-recipe.json')
    assert claim['recipe'] == recipe
    assert load(folder / 'recipe.json')['recipe'] == recipe
    assert recipe['candidate'] == 'W-PM' and recipe['epochs'] == 4
    folds = [folder / f'fold{i}' for i in (0, 1)]
    if not all((p / 'complete.json').exists() for p in folds):
        with locked(BUS / 'B2A.json'):
            data = load(BUS / 'B2A.json')
            data['crossfit_transcripts_wpm'].update(status='INCOMPLETE_DIAGNOSE',
                remote_status=receipt['remote_status'], collected_at=receipt['time'])
            atomic_json(BUS / 'B2A.json', data)
        return {'job': JOB, 'status': 'INCOMPLETE_DIAGNOSE', 'remote_status': receipt['remote_status']}
    for fold in folds:
        identity = load(fold / 'identity.json')
        assert identity['candidate'] == 'W-PM' and identity['epochs'] == 4
        assert identity['repo'] == 'vinai/PhoWhisper-medium'
        assert identity['revision'] == recipe['revision']
        assert identity['learning_rate'] == 2e-5 and identity['effective_batch'] == 16
        assert identity['resume_mode'] is None and identity['max_seconds'] is None
    output = BUS / 'asr-crossfit-wpm-transcripts.jsonl'
    rp = output.with_suffix('.receipt.json')
    if rp.exists():
        result = load(rp)
        assert sha(output) == result['transcripts_sha256']
    else:
        result = assemble(BUS / 'asr-data', folds, output, recipe['screen_cer'])
    assert result['clips'] == 5036 and result['sources'] == 1545 and result['source_disjoint']
    assert result['asr_name'] == 'W-PM' and result['epochs'] == 4
    stamp = now().isoformat()
    rows = []
    for i, fold in enumerate(folds):
        metrics = [json.loads(s) for s in (fold / 'metrics.jsonl').read_text().splitlines()]
        final = next(m for m in metrics if m['epoch'] == 4)
        rows.append({'session': 'B', 'time': stamp, 'job': JOB, 'model': 'W-PM',
                     'checkpoint': f'W-PM-crossfit-fold{i}-epoch4', 'fold': i, 'epoch': 4,
                     'metric': 'crossfit_fold_CER', 'value': final['cer'], 'clips': final['clips'],
                     'recipe': 'Original pretrained PhoWhisper-medium;source-disjoint;Adafactor LR2e-5;effbatch16'})
    rows.append({'session': 'B', 'time': stamp, 'job': JOB, 'model': 'W-PM',
                 'checkpoint': 'W-PM-crossfit-epoch4', 'epoch': 4, 'metric': 'crossfit_CER',
                 'value': result['cer'], 'clips': 5036, 'sources': 1545, 'empty': result['empty'],
                 'transcripts_sha256': result['transcripts_sha256'],
                 'physical_gpu_hours': receipt['physical_gpu_hours_actual']})
    append_results(BUS / 'RESULTS.jsonl', rows)
    record = {**result, 'time': stamp, 'path': str(output), 'job': JOB,
              'receipt_path': str(rp), 'receipt_sha256': sha(rp),
              'initialization': 'Original pretrained vinai/PhoWhisper-medium',
              'revision': recipe['revision'], 'physical_gpu_hours': receipt['physical_gpu_hours_actual'],
              'model_weights_downloaded': False, 'no_public_audio': True}
    with locked(BUS / 'B2A.json'):
        data = load(BUS / 'B2A.json')
        data['crossfit_transcripts_wpm'] = record
        data['v22_5'].update(status='WPM_CROSSFIT_READY', ready_at=stamp,
            A_action='Switch all unstarted noisy arms/segments to these W-PM pools; no running segment restart')
        data['released_to_A'] = [r for r in data.get('released_to_A', []) if r['account'] != 'acc20']
        data['released_to_A'].append({'account': 'acc20', 'hours': receipt['quota_remaining_after'],
            'gpu_hours_remaining': receipt['quota_remaining_after'], 'released_at': stamp,
            'available_until': '2026-11-14T06:30:00+07:00',
            'reason': 'W-PM crossfit READY; available for F3 public p1',
            'after_reset': 'B retains acc18-acc20; coordinate live claims',
            'live_check_required_before_push': True})
        data['updated'] = stamp
        atomic_json(BUS / 'B2A.json', data)
    with locked(BUS / 'B-NOW.md'):
        p = BUS / 'B-NOW.md'; lines = p.read_text().splitlines()
        lines[1] = 'Accounts: acc17/acc20 released to A; other releases in B2A; live inventory/quota required before reuse.'
        lines[6] = f"A HANDOFF NOW: W-PM crossfit READY5036/1545;CER{result['cer']:.6%};empty{result['empty']};asr-crossfit-wpm-transcripts.jsonl+receipt."
        lines[9] = 'A: switch all unstarted noisy arms/segments now; acc20 released for F3 public; running pins preserved; packaging prohibited.'
        lines[-1] = 'Updated: ' + stamp
        p.write_text('\n'.join(lines) + '\n')
    atomic_json(done, record)
    return {'job': JOB, 'status': 'READY', 'cer': result['cer'], 'empty': result['empty'], 'clips': 5036}

def collect():
    claim = next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == JOB)
    assert claim['session'] == 'V22B' and claim['account'] == 'acc20'
    destination = Path('outputs/kaggle') / JOB / 'collected'
    saved = destination / 'collection.json'
    if saved.exists():
        return publish(load(saved), claim)
    assert claim['status'] in {'running', 'claimed'}
    folder = Path(load('kaggle/accounts.local.json')[claim['account']]).expanduser()
    os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
    os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi(); api.authenticate()
    status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    stamp = now()
    with edit_claims(handoff=str(BUS / 'B-NOW.md')) as doc:
        entry = next(c for c in doc['claims'] if c['job'] == JOB)
        entry.update(last_remote_status=status, last_verified_at=stamp.isoformat(),
                     next_status_after=(stamp + datetime.timedelta(minutes=15)).isoformat())
    if status not in TERMINAL:
        return {'job': JOB, 'status': status}
    privacy = load(destination.parent / 'launch/privacy.json')
    assert privacy['verified_private'] and privacy['group_editor_verified']
    destination.mkdir(exist_ok=True)
    pattern = (r'^(asr-followup/(recipe|processes)[.]json|'
        r'asr-followup/fold[01]/(identity|best|complete|metrics|budget-stop|smoke|epoch-[0-9]+-transcripts)[.]jsonl?|'
        r'asr-followup/[^/]+[.]log|wall-result[.]json)$')
    files, token, seen = [], None, set()
    while True:
        page, token = api.kernels_output(claim['kernel_slug'] + '/1', str(destination),
            file_pattern=pattern, force=False, quiet=True, page_size=100, page_token=token)
        files.extend(Path(p) for p in page)
        if not token:
            break
        assert token not in seen; seen.add(token)
    quota = api.quota_view().gpu_quota
    assert quota.time_reserved.total_seconds() == 0
    remaining = (quota.total_time_allowed - quota.time_used).total_seconds() / 3600
    actual = claim['quota_at_claim'] - remaining
    assert actual >= 0
    receipt = {'job': JOB, 'time': stamp.isoformat(), 'account': 'acc20', 'remote_status': status,
               'gpu_hours_actual': actual, 'physical_gpu_hours_actual': actual * 2,
               'quota_remaining_after': remaining, 'experiment_time_cap_seconds': None,
               'model_weights_downloaded': False,
               'files_sha256': {str(p.relative_to(destination)): sha(p) for p in files}}
    atomic_json(saved, receipt)
    with edit_claims(handoff=str(BUS / 'B-NOW.md')) as doc:
        entry = next(c for c in doc['claims'] if c['job'] == JOB)
        entry.update(status='done', collected_at=stamp.isoformat(), gpu_hours_actual=actual,
                     physical_gpu_hours_actual=actual * 2, quota_remaining_after=remaining)
    return {**publish(receipt, claim), 'remote_status': status}

if __name__ == '__main__':
    print(json.dumps(collect()))
