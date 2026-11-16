import concurrent.futures
import hashlib
import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from autopilot_state import atomic_write, now, update_state
from check_training_jobs import parse_status
from kaggle_claims import edit_claims

JOB = 'v7-b-main-resume-01'
ROOT = Path('outputs/kaggle') / JOB
CLI = str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
ACCOUNTS = json.loads(Path('kaggle/accounts.local.json').read_text())
REPORT = ROOT / ('claim-audit-' + datetime.now().strftime('%H%M%S'))
REPORT.mkdir()
TERMINAL = {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}

def call(account, args, label, timeout=55):
    env = dict(os.environ, KAGGLE_API_TOKEN=(Path(ACCOUNTS[account]).expanduser() / 'access_token').read_text().strip())
    log = REPORT / (account + '-' + label + '.local.log')
    try:
        result = subprocess.run([CLI, *args], env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        log.write_text('Local CLI timeout; reconcile remote state before any retry.\n')
        raise RuntimeError('CLI timeout; private report retained') from None
    log.write_text(result.stdout + result.stderr)
    return result

def quota(account):
    r = call(account, ['quota', '--format', 'json'], 'quota')
    if r.returncode:
        return account, None
    q = next(x for x in json.loads(r.stdout) if x['resource'] == 'GPU')
    return account, float(q['remaining'].removesuffix('h'))

def inventory(account):
    items = []
    for page in range(1, 11):
        r = call(account, ['kernels', 'list', '--mine', '--page-size', '200', '--page', str(page), '--sort-by', 'dateRun', '--format', 'json'], f'inventory-{page}')
        if r.returncode:
            raise RuntimeError('Kernel inventory failed')
        batch = json.loads(r.stdout)
        items.extend(batch)
        if len(batch) < 200:
            break
    else:
        raise RuntimeError('Inventory pagination incomplete')
    if not items:
        raise RuntimeError('Verified GPU account has no discoverable owner')
    def check(pair):
        i, item = pair
        cached = [j for j in state['kaggle_jobs'] if j.get('account') == account and j.get('slug') == item['ref'].split('/')[-1] and j.get('last_confirmed_at') and j.get('last_confirmed_status') in TERMINAL]
        if cached and item.get('lastRunTime'):
            confirmed = datetime.fromisoformat(cached[0]['last_confirmed_at'])
            listed = datetime.fromisoformat(item['lastRunTime']).replace(tzinfo=timezone.utc)
            if listed <= confirmed and datetime.now(timezone.utc) - confirmed < timedelta(minutes=15):
                return item, cached[0]['last_confirmed_status']
        r = call(account, ['kernels', 'status', item['ref']], f'status-{i}')
        if r.returncode:
            raise RuntimeError('Kernel status failed')
        return item, parse_status(r.stdout)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(check, enumerate(items)))
    return items[0]['ref'].split('/')[0], statuses

state = json.loads(Path('outputs/train-state.json').read_text())
assert not state['user_paused']
entry = next(j for j in state['kaggle_jobs'] if j['id'] == JOB)
assert entry['status'] == 'PREPARED-NOT-PUSHED'
preflight = json.loads((ROOT / 'preflight.json').read_text())
notebook_hash = hashlib.sha256((ROOT / 'kernel/notebook.ipynb').read_bytes()).hexdigest()
assert notebook_hash == preflight['notebook_sha256'] == entry['notebook_sha256']
assert len(preflight['layouts']) == 4 and all(x['passed'] for x in preflight['layouts'])
audit = json.loads(Path('outputs/kaggle/v6-ft-main-epoch-01/resume-checkpoint-audit.json').read_text())
assert audit['resume_checkpoint'] == 'checkpoint-000205' and audit['best_checkpoint'] == 'checkpoint-000200'

with edit_claims() as doc:
    busy = [c for c in doc['claims'] if c['status'] in ('claimed', 'running')]
    assert len({c['account'] for c in busy if c['session'] == 'B'}) < 3
    assert not any(c['job'] == JOB and c['status'] in ('claimed', 'running', 'done') for c in doc['claims'])
    blocked = {c['account'] for c in doc['claims'] if c['status'] in ('claimed', 'running', 'unavailable')}
    verified = {f'acc{i}' for i in range(1, 6)} | {a for a, e in state['account_onboarding']['results'].items() if e.get('gpu', {}).get('status') == 'PASS'}
    candidates = sorted(set(ACCOUNTS) & verified - blocked)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        quotas = dict(pool.map(quota, candidates))
    ranked = sorted((a for a in candidates if quotas[a] is not None and quotas[a] >= 10), key=lambda a: (-quotas[a], a))
    account = owner = None
    for candidate in ranked:
        candidate_owner, statuses = inventory(candidate)
        active = [(item, status) for item, status in statuses if status not in TERMINAL]
        if active:
            for item, status in active:
                doc['claims'].append(dict(account=candidate, session='unknown', job=item['ref'].split('/')[-1], kernel_slug=item['ref'], status='running', claimed_at=now(), expected_end=(datetime.now(timezone.utc) + timedelta(hours=12)).astimezone().isoformat(), gpu_hours_estimate=0, note='Unclaimed nonterminal kernel discovered by B resume inventory: ' + status))
            continue
        account, owner = candidate, candidate_owner
        break
    if account:
        stamp = now()
        doc['claims'].append(dict(account=account, session='B', job=JOB, kernel_slug='', status='claimed', claimed_at=stamp, expected_end=(datetime.fromisoformat(stamp) + timedelta(hours=7, minutes=30)).isoformat(), gpu_hours_estimate=7, gpu_hours_before=quotas[account], note='Resume verified205/307, preserve best200; unchanged source/data/GPU/dtype/pip. Highest remaining eligible quota plus3h reserve.'))
if not account:
    raise SystemExit('No eligible account; keep waiting, no push.')
atomic_write(REPORT / 'selection.json', {'selected': account, 'gpu_hours_before': quotas[account], 'quotas': quotas, 'checked_at': stamp})
for source, target in [(Path('kaggle/jobs') / JOB / 'kernel-metadata.json', ROOT / 'kernel/kernel-metadata.json'), (Path('kaggle/jobs') / JOB / 'dataset-metadata.json', ROOT / 'upload/dataset-metadata.json')]:
    atomic_write(target, json.loads(source.read_text().replace('<KAGGLE_OWNER>', owner)))
metadata = json.loads((ROOT / 'kernel/kernel-metadata.json').read_text())
assert metadata['is_private'] is True and metadata['kernel_sources'] == []
print(json.dumps({'job': JOB, 'claimed_account': account, 'quota_hours': quotas[account], 'at': stamp}), flush=True)
def claimed(s):
    j = next(j for j in s['kaggle_jobs'] if j['id'] == JOB)
    j.update(account=account, slug=metadata['id'].split('/')[-1], claim_status='claimed', claim_at=stamp, gpu_hours_before=quotas[account], claim_audit=str(REPORT / 'selection.json'))
    return s
update_state('outputs/train-state.json', claimed)
assert not json.loads(Path('outputs/train-state.json').read_text())['user_paused']
r = call(account, ['datasets', 'create', '-p', str(ROOT / 'upload'), '-r', 'skip'], 'dataset-create', timeout=900)
if r.returncode:
    raise RuntimeError('Dataset upload unclear; claim retained, reconcile before retry')
r = call(account, ['datasets', 'status', owner + '/lifemate-' + JOB, '--format', 'json'], 'dataset-status')
if r.returncode or str(json.loads(r.stdout).get('status', '')).lower() != 'ready':
    raise SystemExit('Dataset not READY yet; claim retained, notebook not pushed')
assert not json.loads(Path('outputs/train-state.json').read_text())['user_paused']
r = call(account, ['kernels', 'push', '-p', str(ROOT / 'kernel'), '--accelerator', 'NvidiaTeslaT4', '-t', '25200'], 'kernel-push')
if r.returncode or 'successfully pushed' not in r.stdout.lower():
    raise RuntimeError('Push unclear; retain claim and inspect exact slug before retry')
t = now()
with edit_claims() as doc:
    c = next(c for c in doc['claims'] if c['job'] == JOB and c['session'] == 'B' and c['claimed_at'] == stamp)
    assert c['status'] == 'claimed'
    c.update(status='running', kernel_slug=metadata['id'], pushed_at=t, expected_end=(datetime.fromisoformat(t) + timedelta(hours=7)).isoformat())
def running(s):
    j = next(j for j in s['kaggle_jobs'] if j['id'] == JOB)
    j.update(status='RUNNING', claim_status='running', dataset_upload_status='READY', submitted_at=t, next_status_after=(datetime.fromisoformat(t) + timedelta(minutes=15)).isoformat())
    s['share_actions'].append({'job': JOB, 'account': account, 'kernel_url': 'https://www.kaggle.com/code/' + metadata['id'], 'dataset_url': 'https://www.kaggle.com/datasets/' + owner + '/lifemate-' + JOB, 'action': 'Open Share, add Zalo AI Challenge 2026 with view permission; keep private.', 'created_at': t})
    for q in s['queue_v7_1']:
        if q['id'] == 'B2-main-finish':
            q.update(status='resume-running', command='scripts/check_training_jobs.py --job ' + JOB, job=JOB)
    return s
update_state('outputs/train-state.json', running)
print(json.dumps({'job': JOB, 'account': account, 'status': 'RUNNING', 'submitted_at': t, 'private': True, 'gpu_hours_estimate': 7}), flush=True)
