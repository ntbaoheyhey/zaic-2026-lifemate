"""Check current A buses against completed c720 receipts and five live claims."""
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / 'work/v27'))
from c720_export_contract_v279 import BASE, BUS, load, sha

a, b = load(BUS / 'A2B.json'), load(BUS / 'A2LB.json')
assert not a.get('final_llm') and not b.get('final_llm')
record = a['rolling_candidate']
assert record == b['rolling_candidate']
assert record['stage'] == 'C720_CONTEXT_GO_FIXED_GPU_QUALIFICATION_RUNNING'
assert record['models_downloaded'] and record['local_tensor_GO'] and record['materialized_context_GO']
assert not record['parity_approved'] and not record['image_approved'] and not record['final_llm_selected']
for proof in record['proofs'].values():
    path = root / proof['path']
    assert sha(path) == proof['sha256'] and load(path)['verdict'] == 'GO'
ctx = load(BUS / 'C/v27C-c720-context-v279.json')
assert sha(BASE / 'context-v279/release.json') == ctx['release_sha256']
assert ctx['model_files_rehashed'] == 16 and ctx['model_bytes_rehashed'] == 11924776957
assert ctx['source_files'] == 2979 and ctx['stages'] == 14
assert load(BASE / 'context-v279/release.json')['status'] == 'qualification'
assert not (BASE / 'seal-v279').exists() and not (BASE / 'final-build-v279').exists()
assert not (root / 'outputs/handoff/mac-model.lockdir').exists()
assert a['storage_exception']['blocker'] is None and b['storage_exception']['blocker'] is None
assert b['rolling_export_access_request']['status'] == 'SATISFIED'
assert b['final_parity_file']['owner'] == 'B'
snapshot = root / load(root / 'work/v27/live-v279-A/latest.json')['summary']
observations = load(snapshot)
assert len(observations) == 12 and all(r['complete'] for r in observations)
jobs = [j for row in observations for j in row['jobs']]
assert len(jobs) == 5 and all(j['status'] == 'RUNNING' for j in jobs)
assert {j['job'] for j in jobs} == {j['job'] for j in record['qualification_launches']}
claims = load(root / 'outputs/handoff/kaggle-claims.json')['claims']
for job in jobs:
    claim = next(c for c in claims if c['job'] == job['job'])
    assert claim['session'] == 'V27' and claim['status'] == 'running'
    assert claim['notebook_version'] == 1
assert shutil.disk_usage(root).free >= 95 * 2**30
assert load(BUS / 'LB2A.json')['candidate_job'] == record['candidate_job']
assert load(BUS / 'C/v27C-S3-full-parity-v278.json')['verdict'] == 'NO-GO'
assert load(BUS / 'C/v27C-S2-final-v279.json')['verdict'] == 'GO'
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO', 'separate_checker': True,
    'scope': 'Current A state reconciled to actual completed local c720 context and timestamped five-running-job snapshot only.',
    'context_sha256': ctx['release_sha256'], 'running_jobs': [j['job'] for j in jobs],
    'snapshot': str(snapshot.relative_to(root)), 'snapshot_sha256': sha(snapshot),
    'proof_count': len(record['proofs']), 'disk_free_gib': shutil.disk_usage(root).free / 2**30,
    'mac_lock_released': True, 'final_llm_selected': False, 'image_approved': False}
target = BUS / 'C/v27C-c720-current-state-0916-v279.json'
with target.open('x') as handle:
    json.dump(report, handle, indent=2)
print(json.dumps(report))
