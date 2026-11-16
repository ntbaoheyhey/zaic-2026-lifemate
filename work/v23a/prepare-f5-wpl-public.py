"""Seal either Friday-final public shard independently using one frozen ASR pair."""
import argparse
import base64
import json
import math
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path[:0] = ['scripts', 'src', 'work/v22']
from v22_evaluate import checkpoint_spec
from v22_public import prepare_job
from v22_training import sha
from v208_public_worker import validate_plan
from friday_public_asr import resolve
from lifemate.run_io import atomic_json

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('arm', choices=['F5'])
p.add_argument('--accounts', nargs=2)
p.add_argument('--shard', type=int, choices=[0, 1])
p.add_argument('--account')
p.add_argument('--attempt', type=int, choices=[1, 2, 3], default=1)
p.add_argument('--defer-pilot', action='store_true', help='Prepare CPU inputs while an owned pilot holds the account; launch still requires a free account')
p.add_argument('--seconds', type=int, help='Optional smaller public-inference wall cap')
a = p.parse_args()
if a.accounts:
    assert a.shard is None and a.account is None
    for index, account in enumerate(a.accounts):
        command = [sys.executable, __file__, a.arm, '--shard', str(index), '--account', account, '--attempt', str(a.attempt)]
        if a.defer_pilot:
            command.append('--defer-pilot')
        if a.seconds is not None:
            command.extend(['--seconds', str(a.seconds)])
        subprocess.run(command, check=True)
    raise SystemExit(0)
else:
    assert a.shard is not None and a.account
    requested = [(a.shard, a.account)]
load = lambda path: json.loads(Path(path).read_text())
bus = Path('outputs/handoff/v22')
claims = load('outputs/handoff/kaggle-claims.json')['claims']
job = 'v22a-f5-fri-seg01-r02' if a.arm == 'F5' else f'v22a-{a.arm.lower()}-fri-seg01'
claim = next(c for c in claims if c['job'] == job)
assert claim['session'] in {'V22A', 'V23A'} and claim['status'] in {'done', 'failed'}
collected = Path('outputs/kaggle') / job / 'collected'
receipt = load(collected / 'collection.json')
plan_path = Path('kaggle/jobs') / job / 'plan.local.json'
plan = load(plan_path)
assert receipt['job'] == job and receipt['weights_downloaded'] is False
latest = load(collected / 'fit/latest.json')
checkpoint = latest['checkpoint']
folder = collected / 'fit/checkpoints' / checkpoint
for relative in ['fit/latest.json', 'fit/input-provenance.json', f'fit/checkpoints/{checkpoint}/training.json', f'fit/checkpoints/{checkpoint}/input-provenance.json']:
    assert sha(collected / relative) == receipt['files_sha256'][relative]
assert sha(folder / 'input-provenance.json') == sha(collected / 'fit/input-provenance.json')
b = load(bus / 'B2A.json')
manifest_path = bus / 'A8-friday-public.json'
manifest = load(manifest_path) if manifest_path.exists() else {'authorization': 'USER-APPROVED v22.5-A', 'arms': {}}
existing = manifest['arms'].get(a.arm + '-WPL', {})
frozen = existing.get('asr_selected_record') or b.get('asr_final') or b['asr_for_eval']
selected = resolve({'asr_final': frozen})
assert selected['kind'] == 'whisper' and selected['name'] == 'W-PL'
released = {r if isinstance(r, str) else r['account'] for r in b.get('released_to_A', [])}
reserved = set(load(bus / 'A2B.json').get('v22_2', {}).get('B_account_plan_after_reset', ['acc18', 'acc19', 'acc20'])) - released
for index, account in requested:
    assert account != 'acc13' and account not in reserved
    assert account in ({'acc11','acc12','acc14','acc15','acc16','acc17','acc21'} | released)
    if a.arm == 'F4': assert account == ['acc15', 'acc16'][index]
    elif a.arm == 'F3' and index == 0: assert account == 'acc17'
    else: assert account in ({f'acc{i}' for i in range(1, 17)} | {'acc21'} | released)
stage = Path('work/v23a') / 'f5-seg1-wpl-public'
stage.mkdir(exist_ok=True)

# Pin one inference source for both shards, including when they start at different times.
code_root = stage / 'inference-source'
source_receipt = stage / 'inference-source-pins.json'
if source_receipt.exists():
    for name, pin in load(source_receipt).items():
        assert sha(code_root / name) == pin
else:
    assert not code_root.exists()
    pins = {}
    for directory in ('scripts', 'src'):
        for source in Path(directory).rglob('*.py'):
            target = code_root / source
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
            pins[source.as_posix()] = sha(target)
    atomic_json(source_receipt, pins)

spec = checkpoint_spec(plan['config'], folder)
spec['adapter_directory'] = f'checkpoints/{checkpoint}/adapter'
spec['checkpoint_record'] = f'checkpoints/{checkpoint}/training.json'
spec['asr_sha256'] = selected['pins']
spec_path = stage / 'spec.json'
if spec_path.exists(): assert load(spec_path) == spec
else: atomic_json(spec_path, spec)
metadata = stage / 'asr'
metadata.mkdir(exist_ok=True)
for name, data in selected['metadata'].items():
    dest = metadata / name
    dest.write_bytes(data)
    assert sha(dest) == selected['pins'][name]
mapping = load('kaggle/accounts.local.json')
rows = {r['index']: r for r in existing.get('shards', [])}
for index, account in requested:
    suffix = '-01' if a.attempt == 1 else f'-r{a.attempt:02d}'
    out = Path('kaggle/jobs') / f'v23a-{a.arm.lower()}-seg1-wpl-public-p{index}{suffix}'
    current_claims = load('outputs/handoff/kaggle-claims.json')['claims']
    if a.attempt > 1:
        prior = rows[index]
        previous = next(c for c in current_claims if c['job'] == prior['job'])
        assert previous['status'] == 'failed' and previous['account'] == account
        assert previous['last_remote_status'] in {'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}
    if any(c['job'] == out.name for c in current_claims):
        assert index in rows and rows[index]['account'] == account
        continue
    active = [c for c in current_claims if c['account'] == account and c['status'] in {'running', 'claimed', 'reserved', 'unavailable'}]
    assert not active or (a.defer_pilot and all(c['session'] in {'V22A', 'V23A'} and c['job'].startswith('v234a-p-') and c['status'] == 'running' for c in active)), 'Only an owned running pilot may defer CPU preparation'
    folder = Path(mapping[account]).expanduser()
    os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
    os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi()
    api.authenticate()
    q = api.quota_view().gpu_quota
    remaining = (q.total_time_allowed - q.time_used - q.time_reserved).total_seconds() / 3600
    cutoff = datetime.fromisoformat('2026-11-14T06:30:00+07:00')
    hours_to_cutoff = (cutoff - datetime.now().astimezone()).total_seconds() / 3600
    cap = math.floor(min(4, remaining - .1, hours_to_cutoff) * 3600)
    if a.seconds is not None:
        assert 0 < a.seconds <= cap
        cap = a.seconds
    if active:
        latest_end = max(datetime.fromisoformat(c['expected_end']) for c in active)
        assert (cutoff - latest_end).total_seconds() >= cap + 600, 'Keep ten minutes between the pilot deadline and public start'
    assert cap > 0 and q.time_reserved.total_seconds() == 0
    if a.arm == 'F5':
        assert remaining >= 4
        for primary in ('F4', 'F3'):
            assert len(manifest['arms'].get(primary, {}).get('shards', [])) == 2
            for primary_shard in manifest['arms'][primary]['shards']:
                assert any(c['job'] == primary_shard['job'] and c['status'] in {'running', 'done'} for c in current_claims)
    if out.exists():
        old_plan = load(out / 'plan.local.json')
        assert json.loads(base64.b64decode(old_plan['files']['spec.json'])) == spec
        pre = load(out / 'preflight.json')
        assert pre['hard_wall_seconds'] <= cap
    else:
        pre = prepare_job(Path.home() / 'Downloads/train+public_test', plan_path, spec_path, code_root, metadata, out, index, selected['name'], selected['kind'], cap)
    validate_plan(load(out / 'plan.local.json'))
    atomic_json(out / 'cpu-preflight.json', {**pre, 'passed': True, 'source_job': job, 'checkpoint': checkpoint, 'watchdog_seconds': 50, 'actual_public_inputs': 317, 'no_training': True})
    history = list(rows.get(index, {}).get('previous_attempts', []))
    if a.attempt > 1:
        history.append({'job': rows[index]['job'], 'status': 'failed', 'diagnosis': 'Kaggle rejected failed-parent kernel input; attach SHA-matched private checkpoint dataset'})
    rows[index] = {'job': out.name, 'account': account, 'index': index, 'attempt': a.attempt, 'previous_attempts': history, 'cap_hours': pre['hard_wall_seconds'] / 3600, 'checkpoint': checkpoint, 'source_job': job, 'spec_sha256': sha(spec_path), 'asr': selected['name'], 'asr_source': selected['source'], 'status': 'CPU_PREPARED', 'blocked_by_pilot_jobs': [c['job'] for c in active], 'launch_before': (cutoff - timedelta(seconds=cap)).isoformat()}
    manifest['arms'][a.arm + '-WPL'] = {'checkpoint': checkpoint, 'source_job': job, 'spec': str(spec_path), 'asr': selected['name'], 'asr_kind': selected['kind'], 'asr_source': selected['source'], 'asr_selected_record': frozen, 'watchdog': 50, 'shards': [rows[k] for k in sorted(rows)], 'prepared_at': datetime.now().astimezone().isoformat(), 'empty_reference': 65}
    atomic_json(manifest_path, manifest)
print(json.dumps({'arm': a.arm, 'checkpoint': checkpoint, 'prepared_indices': [k for k, _ in requested], 'gpu_jobs_launched': 0}))
