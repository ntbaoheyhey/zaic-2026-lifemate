"""Record one owned-account access observation and a bounded A2LB request."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / p) for p in ('scripts', 'src', 'outputs/handoff/v22/A/g1/operations-source-v1', 'outputs/kaggle/group-sharing-20261105-01')]
from share_records import metadata
from v25_collect import authenticate

load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
bus = root / 'outputs/handoff/v22'
target = root / 'outputs/release/v27-g1d-c720/export-access-observation-v279.json'
assert not target.exists()
proposal = load(bus / 'LB2A.json')
assert proposal['candidate_job'] == 'v27lb-g1d-c720-public-01'
assert proposal['export_job'] == 'v27lb-g1d-c720-merge-01'
owned = load(bus / 'LANES.json')['lanes']['A']['accounts']
accounts = ['acc4', 'acc12', 'acc6', 'acc19', 'acc14']
assert set(accounts) <= set(owned)
observation = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
               'account': 'acc4', 'job': proposal['export_job'],
               'kernel': proposal['export_kernel'], 'claims_written': False}
api = authenticate(root, 'acc4')
try:
    observation['remote_status'] = str(api.kernels_status(proposal['export_kernel']).status).split('.')[-1]
    with api.build_kaggle_client() as client:
        detail = metadata(client, {'kind': 'kernels', 'ref': proposal['export_kernel']})
    assert detail['isPrivate'] and detail['currentVersionNumber'] == 1
    observation['metadata_access'] = 'PASS_PRIVATE_VERSION1'
except Exception as exc:  # noqa: BLE001 -- redact provider errors at this read-only boundary; never grant GO
    observation['metadata_access'] = 'NOT_VERIFIED'
    observation['error_type'] = type(exc).__name__
    observation['http_status'] = getattr(getattr(exc, 'response', None), 'status_code', None)
target.write_text(json.dumps(observation, indent=2) + '\n')
doc = load(bus / 'A2LB.json')
assert not doc.get('final_llm')
doc['rolling_export_access_request'] = {
    'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'export_job': proposal['export_job'], 'kernel': proposal['export_kernel'],
    'A_accounts': accounts,
    'request': 'At export terminal, collect/check B metadata and publish export GO. Verify or grant these A accounts private read access to the exact version1 export for c720 qualification; preserve group sharing. A will independently check mounted input access before launch.',
    'A_observation': str(target.relative_to(root)), 'A_observation_sha256': sha(target),
    'planned_jobs': [
        {'job': 'v27b-c720-p50-p0-01', 'account': 'acc4'},
        {'job': 'v27b-c720-p50-p1-01', 'account': 'acc12'},
        {'job': 'v27b-c720-p30-p0-01', 'account': 'acc6'},
        {'job': 'v27b-c720-p30-p1-01', 'account': 'acc19'},
        {'job': 'v27b-c720-notebook-p0-01', 'account': 'acc14'}],
    'wall_cap_seconds_per_job': 10800, 'physical_gpu_hours_per_job': 6,
    'scope': 'Access request and prospective assignment only; no launch admission or final selection.'}
doc['storage_decision_pending'] = {
    'status': 'USER_EXCEPTION_REQUESTED_NOT_APPROVED',
    'proposal': 'work/v27/c720-storage-exception-proposal-v279.md',
    'review': 'work/v27/c720-storage-exception-review-v279.json',
    'request': 'User was asked whether A may remove exactly the two failed S1/S1b tars or the user will free storage. No deletion authorization yet.',
    'B_action': 'No B cleanup, local model download or permission to change A artifacts is requested.'}
(bus / 'A2LB.json').write_text(json.dumps(doc, indent=2) + '\n')
print(json.dumps(observation))
