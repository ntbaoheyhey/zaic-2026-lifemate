"""Preserve full original S2 queued-account inventories; never launch."""
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(repo / path) for path in (
    'scripts', 'src', 'outputs/handoff/v22/A/g1/operations-source-v1',
    'outputs/kaggle/group-sharing-20261105-01')]
from v25_collect import authenticate
from kaggle_claims import edit_claims, live_admission
from share_records import metadata

owned = json.loads((repo / 'outputs/handoff/v22/LANES.json').read_text())['lanes']['A']['accounts']
for account, job in [('acc3', 'v27b-s2pre-p50-p0-01'), ('acc19', 'v27b-s2pre-p50-p1-01')]:
    assert account in owned
    target = repo / f'work/v27/s2-queue-diagnosis-v279-{account}.json'
    assert not target.exists(), 'Preserve earlier complete diagnosis'
    with edit_claims(repo / 'outputs/handoff/kaggle-claims.json', timeout=30,
                     handoff=str(repo / 'outputs/handoff/v22/V27-NOW.md')) as doc:
        evidence = live_admission(authenticate(repo, account), metadata, doc, 'V27', account, 0,
            next_deadline='2026-11-16T10:00:00+07:00',
            concurrency_path=repo / 'outputs/handoff/kaggle-concurrency.json')
        claim = next(row for row in doc['claims'] if row['job'] == job)
        assert claim['account'] == account and claim['session'] == 'V27'
        report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
            'account': account, 'job': job, 'status': claim.get('last_remote_status'),
            'submitted_at': claim['submitted_at'],
            'first_running_observed_at': claim.get('first_running_observed_at'),
            'inventory': evidence, 'new_job_started': False,
            'provider_queue_cause': 'Not exposed by API'}
    with target.open('x') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps({key: report[key] for key in (
        'account', 'job', 'time', 'status', 'submitted_at', 'first_running_observed_at')}
        | {'inventory_entries': len(evidence['kernels']),
           'active_gpu_jobs': evidence['inventory_gpu_jobs'],
           'quota_hours': evidence['gpu_hours_remaining'], 'new_job_started': False}), flush=True)
