"""Launch the fixed, already prepared F4 export after fresh owned admission."""
import importlib.util
import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from kaggle_common import (BUS, atomic_json, authenticate, load, locked,
                           metadata, now, sha, share)
from kaggle_claims import edit_claims, gpu_batch_limit, mark_overlap, observe_remote_status
from v20_g1_evaluate import verify_files

module = importlib.util.spec_from_file_location('f4_admission', 'work/v26b/f4-admission.py')
admission_module = importlib.util.module_from_spec(module)
module.loader.exec_module(admission_module)
account = admission_module.ACCOUNT
prepared = admission_module.PREP
pre = load(prepared / 'preflight.json')
plan = load(prepared / 'plan.local.json')
job_id = pre['job']
job = Path('kaggle/jobs') / job_id
out = Path('outputs/kaggle') / job_id / 'launch'
assert job_id == 'v26b-f4-merge-01'
assert not job.exists() and not out.exists(), 'Preserve any previous attempt; reconcile first'
assert (BUS / 'v24B-B12.done').exists()
assert load(BUS / 'C2B.json')['tar_verdict']['status'] == 'GO'
assert sha(prepared / 'notebook.ipynb') == pre['notebook_sha256']
assert sha(prepared / 'plan.local.json') == pre['plan_sha256']
assert sha(prepared / 'source/release.json') == pre['source_release_sha256']
source = load(prepared / 'source/release.json')
verify_files(prepared / 'source', source['source_sha256'])
assert plan['mode'] == 'merge' and plan['training'] is False
assert plan['hard_wall_seconds'] == 3600 and plan['physical_gpu_hour_cap'] == 2
assert pre['transport_roundtrip'] == 'PASS' and pre['source_files_verified'] == 474
selected = load(BUS / 'A2B.json')['best_llm_now']
assert selected['checkpoint'] == 'F4-c6188'
assert selected['spec_sha256'] == pre['spec_sha256']
assert selected['public_sha256'] == pre['reference_sha256']
loan = next(x for x in load(BUS / 'B2A.json')['released_to_A'] if x.get('account') == account)
assert datetime.fromisoformat(loan['available_until']) < now()
assert now() + timedelta(hours=1) < datetime.fromisoformat('2026-11-15T20:30:00+07:00')
assert shutil.disk_usage('.').free >= 95 * 1024**3
correction = load('outputs/release/v24-solution1-c21-013/source-correction.json')
assert source['source_commit'] == correction['source_commit']
assert sha('work/v24b/s1-deadline-fix-full-unittest.log') == correction['full_suite_log_sha256']
assert sha('work/v24b/s1-deadline-fix-ruff.log') == correction['ruff_log_sha256']
assert 'OK (skipped=48)' in Path('work/v24b/s1-deadline-fix-full-unittest.log').read_text()
assert 'All checks passed!' in Path('work/v24b/s1-deadline-fix-ruff.log').read_text()

(job / 'kernel').mkdir(parents=True)
out.mkdir(parents=True)
shutil.copyfile(prepared / 'notebook.ipynb', job / 'kernel/notebook.ipynb')
atomic_json(job / 'cpu-preflight.json', {**pre, 'plan': plan, 'kernels': pre['kernel_sources']})
registration = {
    'time': now().isoformat(), 'job': job_id, 'session': 'V26B', 'policy': 'v26-B',
    'purpose': 'Fixed F4-c6188 alpha1 inference export for S2-pre; frozen WPL all5036e4.',
    'source_commit': source['source_commit'], 'source_is_final_controller': False,
    'evidence': '474 source pins and transport roundtrip PASS; selected merge helpers match scored F4; unchanged source full2132 tests/48 skips and Ruff PASS.',
    'source_preflight': 'work/v26b/f4-weights-preparation/preflight.json',
    'source_preflight_sha256': sha(prepared / 'preflight.json'),
    'pass': 'Exact selected adapter/base pins; alpha1 untied FP16; model hashes/sizes and conservative5954729216 total; no base export; immutable source; no prediction or parity claim.',
    'wall_cap_hours': 1, 'physical_gpu_hour_cap': 2, 'attempt': 1,
    'training': False, 'new_data_upload': False, 'S1_unchanged': True,
}
atomic_json(job / 'preregistration.json', registration)
with locked(BUS / 'B-NOW.md'):
    p = BUS / 'B-NOW.md'
    lines = p.read_text().splitlines()
    lines[2] = 'Current action: launch fixed F4 weights export after fresh owned inventory/quota/claim admission.'
    lines[-1] = 'Updated: ' + now().isoformat()
    p.write_text('\n'.join(lines) + '\n')

api, owner = authenticate(account)
dependencies = []
with api.build_kaggle_client() as client:
    for kind, refs in [('datasets', pre['datasets']), ('kernels', pre['kernel_sources'])]:
        for ref in refs:
            value = metadata(client, {'kind': kind, 'ref': ref})
            assert value['isPrivate']
            if kind == 'kernels':
                assert value['currentVersionNumber'] == selected['source_notebook_version']
            dependencies.append({'kind': kind, 'ref': ref, 'metadata': value})
atomic_json(out / 'dependency-access.json', {'time': now().isoformat(), 'dependencies': dependencies})
meta = {'id': owner + '/zaic26-' + job_id, 'title': 'ZAIC26 ' + job_id,
        'code_file': 'notebook.ipynb', 'language': 'python', 'kernel_type': 'notebook',
        'is_private': True, 'enable_gpu': True, 'enable_internet': True,
        'dataset_sources': pre['datasets'], 'kernel_sources': pre['kernel_sources'],
        'competition_sources': []}
atomic_json(job / 'kernel/kernel-metadata.json', meta)
with edit_claims(handoff=str(BUS / 'B-NOW.md'), timeout=60) as claims:
    assert not any(c['job'] == job_id for c in claims['claims'])
    observed = admission_module.inventory(api)
    assert not any(k['ref'] == meta['id'] for k in observed['kernels'])
    active_jobs = admission_module.admission(claims, observed)
    assert not active_jobs, 'This weights export takes the freshly idle owned slot only'
    atomic_json(out / 'inventory.json', {
        **observed, 'active_jobs': active_jobs, 'gpu_batch_concurrent': gpu_batch_limit(),
        'new_cap_hours': 1.0, 'quota_margin_hours': 1.0,
    })
    claim = {'account': account, 'session': 'V26B', 'job': job_id,
             'kernel_slug': meta['id'], 'status': 'claimed',
             'claimed_at': now().isoformat(),
             'expected_end': (now() + timedelta(hours=1)).isoformat(),
             'gpu_hours_estimate': 1.0, 'quota_at_claim': observed['remaining_hours'],
             'authorization': 'USER-APPROVED v26-B', 'attempt': 1, 'gpu_enabled': True,
             'note': 'Fixed F4-final weights only; no D controller integration or parity; physicalcap2h; source/preflight pinned.'}
    mark_overlap(claims, claim)
    claims['claims'].append(claim)
    atomic_json(out / 'claim.json', claim)
atomic_json(out / 'push-attempt.json', {'time': now().isoformat(),
                                     'notebook_sha256': pre['notebook_sha256']})
result = api.kernels_push(str(job / 'kernel'), timeout='3600', acc='NvidiaTeslaT4').to_dict()
atomic_json(out / 'push-result.json', result)
assert result.get('versionNumber') == 1 and not result.get('error')
assert not result.get('invalidDatasetSources') and not result.get('invalidKernelSources')
actual = result['ref'].removeprefix('/code/')
status = str(api.kernels_status(actual).status).split('.')[-1]
with edit_claims(handoff=str(BUS / 'B-NOW.md'), timeout=60) as claims:
    claim = next(c for c in claims['claims'] if c['job'] == job_id)
    claim.update(status='running', kernel_slug=actual, submitted_at=now().isoformat(),
                 notebook_version=1, next_status_after=(now() + timedelta(minutes=15)).isoformat())
    observe_remote_status(claim, status, at=now())
share(api, owner, 'kernels', actual, out / 'privacy.json')
receipt = {'time': now().isoformat(), 'status': status, 'job': job_id, 'account': account,
           'source_commit': source['source_commit'], 'checkpoint': 'F4-c6188',
           'notebook_version': 1, 'notebook_sha256': pre['notebook_sha256'],
           'wall_cap_hours': 1, 'physical_gpu_hour_cap': 2,
           'quota_before': observed['remaining_hours'], 'inventory_complete': True,
           'private_group_shared': True, 'new_data_upload': False,
           'weights_downloaded': False, 'parity_measured': False,
           'final_controller_integrated': False, 'S1_unchanged': True}
atomic_json('outputs/release/v26-s2-pre/f4-export-launch.json', receipt)
with locked(BUS / 'B2A.json'):
    bus = load(BUS / 'B2A.json')
    bus['f4_weights_export'] = receipt
    bus['updated_at'] = receipt['time']
    row = next(r for r in bus['released_to_A'] if r.get('account') == account)
    row.setdefault('previous_B_release_records', []).append(
        {k: v for k, v in row.items() if k != 'previous_B_release_records'})
    row.update(status='RECLAIMED_BY_B_AFTER_LOAN_WINDOW', reclaimed_at=receipt['time'],
               reason='06:00 loan boundary passed; fresh complete inventory idle and no A active claims; fixed F4 export launched by B.')
    atomic_json(BUS / 'B2A.json', bus)
with Path('outputs/release/v26-s2-pre/STATE.md').open('a') as handle:
    handle.write('\n' + receipt['time'] + ': Fixed F4 weights export ' + job_id +
                 ' submitted, status' + status + ', cap1h/physical2h; complete owned idle inventory, quota and private dependencies verified. Collect terminal metadata first, then only inference weights after disk check. No D controller or GPU parity claim.\n')
print(json.dumps(receipt))
