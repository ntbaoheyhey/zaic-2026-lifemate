"""Read-only reconciliation of the one S3 SaveKernel TLS-handshake failure."""
import copy
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src'),
    str(root / 'outputs/handoff/v22/A/g1/operations-source-v1'), str(root / 'outputs/kaggle/group-sharing-20261105-01')]
from kaggle_claims import live_admission
from share_records import metadata
from v25_collect import authenticate
from lifemate.run_io import atomic_json
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest

job, account = 'v27b-g1d-first-merge-01', 'acc4'
launch = root / 'outputs/kaggle' / job / 'launch'
meta = json.loads((launch / 'kernel/kernel-metadata.json').read_text())
api = authenticate(root, account)
with api.build_kaggle_client() as client:
    request = IntrospectTokenRequest()
    request.token = client.api_token
    identity = client.security.oauth_client.introspect_token(request)
    assert identity.active and identity.username == meta['id'].split('/')[0]
try:
    status = str(api.kernels_status(meta['id']).status).split('.')[-1]
except Exception as error:
    code = getattr(getattr(error, 'response', None), 'status_code', None)
    if code is None:
        code = getattr(getattr(error.__context__, 'response', None), 'status_code', None)
    assert code in {403, 404}, (type(error).__name__, code)
    status = f'OWNER_STATUS_UNAVAILABLE_{code}'
print(json.dumps({'job': job, 'remote_status': status}), flush=True)
if not status.startswith('OWNER_STATUS_UNAVAILABLE_'):
    atomic_json(launch / 'push-reconciliation.json', {'time': datetime.now().astimezone().isoformat(),
        'job': job, 'status': status, 'absent': False, 'action': 'Preserve existing remote job; verify notebook bytes before adopting'})
    raise SystemExit(2)
document = json.loads((root / 'outputs/handoff/kaggle-claims.json').read_text())
claim = next(c for c in document['claims'] if c['job'] == job)
assert claim['account'] == account and claim['status'] == 'claimed'
probe = copy.deepcopy(document)
probe['claims'] = [c for c in probe['claims'] if c['job'] != job]
inventory = live_admission(api, metadata, probe, 'V27', account, 1.0,
    next_deadline='2026-11-15T21:00:00+07:00', new_kernel=meta['id'],
    concurrency_path=root / 'outputs/handoff/kaggle-concurrency.json')
assert all(row['ref'] != meta['id'] for row in inventory['kernels'])
atomic_json(launch / 'push-reconciliation.json', {'time': datetime.now().astimezone().isoformat(),
    'job': job, 'status': status, 'absent': True, 'inventory': inventory,
    'mutation_retried': False, 'authenticated_exact_owner': True,
    'diagnosis': 'Original SaveKernel failed in TLS do_handshake before an HTTP response; owner status cannot resolve the slug and complete exact-owner live inventory contains no remote job.'})
print(json.dumps({'job': job, 'absence_confirmed': True, 'complete_inventory': True}), flush=True)
