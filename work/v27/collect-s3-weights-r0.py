"""Collect the exact S3 export using the proven F4 merge/adopt contracts."""
import argparse
import fcntl
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / p) for p in ('.worktrees/ship/scripts', 'scripts', 'src',
    'outputs/handoff/v22/A/g1/operations-source-v1')]
from lifemate.run_io import atomic_json
from kaggle_claims import edit_claims, observe_remote_status
from v24_release_collect import adopt, merge_contract, verify_model
from v25_collect import authenticate

job = 'v27b-g1d-first-merge-01'
base = root / 'outputs/release/v27-s3'
prep = base / 'weights-preparation-r02'
out = root / 'outputs/kaggle' / job / 'collected'
context = base / 'weights-export-context'
bus = root / 'outputs/handoff/v22'
load = lambda path: json.loads(Path(path).read_text())
now = lambda: datetime.now().astimezone().isoformat()

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def claim():
    item = next(c for c in load(root / 'outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == job)
    assert (item['session'], item['account'], item['notebook_version']) == ('V27', 'acc4', 1)
    return item

def download(api, pattern):
    token, seen = None, set()
    while True:
        _, token = api.kernels_output(claim()['kernel_slug'] + '/1', str(out),
            file_pattern=pattern, quiet=True, force=False, page_size=100, page_token=token)
        if not token:
            break
        assert token not in seen
        seen.add(token)

def raw_contract():
    pre, plan = load(prep / 'preflight.json'), load(prep / 'plan.local.json')
    review = load(bus / 'C/v27C-S3-weight-export-plan.json')
    assert review['verdict'] == 'GO' and review['job'] == job
    for name, key in [('notebook.ipynb', 'notebook_sha256'), ('plan.local.json', 'plan_sha256'),
                      ('source/release.json', 'source_release_sha256'), ('preflight.json', 'preflight_sha256')]:
        assert sha(prep / name) == review[key]
    terminal = load(out / 'terminal.json')
    assert terminal['remote_status'] == 'COMPLETE' and terminal['kernel_slug'] == claim()['kernel_slug']
    for name, pin in terminal['files_sha256'].items():
        path = (out / name).resolve()
        assert path.is_relative_to(out.resolve()) and sha(path) == pin
    wall = load(out / 'wall-result.json')
    assert wall['exit_code'] == 0 and wall['hard_wall_seconds'] == 3600
    assert wall['physical_gpu_hour_cap'] == 2
    source, qualified = load(prep / 'source/release.json'), load(out / 'release/release.json')
    result, runtime = load(out / 'merge-result.json'), load(out / 'runtime.json')
    size = merge_contract(source, qualified, result, runtime)
    assert result['release_sha256'] == sha(out / 'release/release.json')
    spec, provenance = plan['spec'], result['provenance']
    assert provenance['base_files_sha256'] == spec['base_sha256']
    assert provenance['adapter_files_sha256'] == spec['adapter_sha256']
    assert provenance['checkpoint_spec_sha256'] == pre['spec_sha256']
    assert provenance['canonical_spec_sha256'] == hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    assert provenance['alpha'] == 1 and provenance['inference_transform'] == 'untied-merge-cache-i10'
    assert spec['job'] == 'v26a-g1d-pilot-03'
    return qualified, result, size

def metadata():
    assert not (out / 'terminal.json').exists()
    item = claim()
    api = authenticate(root, item['account'])
    status = str(api.kernels_status(item['kernel_slug']).status).split('.')[-1]
    assert status in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}
    privacy = load(out.parent / 'launch/privacy.json')
    assert privacy['private'] and privacy['group_editor_verified']
    out.mkdir(parents=True, exist_ok=True)
    download(api, r'^install[.]log$|^(runtime|wall-result|merge-result)[.]json$|^release/release[.]json$')
    quota = api.quota_view().gpu_quota
    receipt = {'time': now(), 'job': job, 'remote_status': status,
        'kernel_slug': item['kernel_slug'], 'notebook_version': 1,
        'quota_remaining_after': (quota.total_time_allowed-quota.time_used-quota.time_reserved).total_seconds()/3600,
        'weights_downloaded': False, 'files_sha256': {
            str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}}
    atomic_json(out / 'terminal.json', receipt)
    with edit_claims(root / 'outputs/handoff/kaggle-claims.json', timeout=30, handoff=str(bus / 'V27-NOW.md')) as doc:
        current = next(c for c in doc['claims'] if c['job'] == job)
        observe_remote_status(current, status, at=datetime.fromisoformat(receipt['time']))
    qualified, result, size = raw_contract()
    atomic_json(base / 'weights-metadata-produced.json', {'time': now(), 'job': job,
        'status': 'PRODUCED_AWAIT_CHECKER', 'model_bytes': size,
        'release_sha256': result['release_sha256'], 'terminal_sha256': sha(out / 'terminal.json')})
    print(json.dumps({'job': job, 'metadata': status, 'model_bytes': size}), flush=True)

def check_metadata():
    qualified, result, size = raw_contract()
    path = bus / 'C/v27C-S3-weights-export-metadata.json'
    assert not path.exists()
    atomic_json(path, {'time': now(), 'verdict': 'GO', 'job': job, 'model_bytes': size,
        'scope': 'Exact scored G1d-first inference export metadata; local weights, parity and image remain unqualified.',
        'producer_metrics_read': False, 'release_sha256': result['release_sha256'],
        'terminal_sha256': sha(out / 'terminal.json'), 'plan_sha256': sha(prep / 'plan.local.json')})
    print(json.dumps({'job': job, 'verdict': 'GO', 'scope': 'export metadata'}), flush=True)

def weights():
    review = load(bus / 'C/v27C-S3-weights-export-metadata.json')
    assert review['verdict'] == 'GO' and review['terminal_sha256'] == sha(out / 'terminal.json')
    qualified, result, size = raw_contract()
    free = shutil.disk_usage(root).free
    assert free >= 95 * 2**30 and free-size >= 80 * 2**30
    assert not (base / 'weights-collection.json').exists()
    if not context.exists():
        shutil.copytree(prep / 'source', context)
    assert load(context / 'release.json')['status'] == 'source-only'
    names = ['release/package/models/' + model + '/' + name
             for model, record in qualified['models'].items() for name in record['files_sha256']]
    api = authenticate(root, 'acc4')
    print(json.dumps({'job': job, 'phase': 'download', 'bytes': size, 'time': now()}), flush=True)
    download(api, '^(?:' + '|'.join(re.escape(n) for n in names) + ')$')
    assert shutil.disk_usage(root).free >= 80 * 2**30
    adopted = adopt(context, out / 'release/package/models', out / 'release/release.json',
                    out / 'merge-result.json', out / 'runtime.json')
    merged = context / 'package/models/llm/merge-receipt.json'
    assert sha(merged) == result['provenance']['merge_receipt_sha256']
    merge = load(merged)
    assert merge['alpha'] == 1 and merge['embedding']['unchanged'] is True
    record = {'time': now(), 'job': job, 'weights_downloaded': True,
        'model_bytes': size, 'context': str(context.relative_to(root)), **adopted}
    atomic_json(base / 'weights-collection.json', record)
    with edit_claims(root / 'outputs/handoff/kaggle-claims.json', timeout=30, handoff=str(bus / 'V27-NOW.md')) as doc:
        current = next(c for c in doc['claims'] if c['job'] == job)
        current.update(status='done', collected_at=record['time'], last_remote_status='COMPLETE')
    print(json.dumps({'job': job, 'status': record['status'], 'time': record['time']}), flush=True)

def check_weights():
    qualified, result, size = raw_contract()
    assert sha(context / 'release.json') == result['release_sha256']
    for model, record in qualified['models'].items():
        verify_model(context / 'package/models' / model, record)
    path = bus / 'C/v27C-S3-local-weights.json'
    assert not path.exists()
    atomic_json(path, {'time': now(), 'verdict': 'GO', 'job': job,
        'scope': 'Local inference weights and conservative tensor counts only; no image or parity approval.',
        'model_bytes': size, 'release_sha256': sha(context / 'release.json'),
        'models': qualified['models'], 'producer_metrics_read': False})
    print(json.dumps({'job': job, 'verdict': 'GO', 'scope': 'local inference weights'}), flush=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['metadata', 'check-metadata', 'weights', 'check-weights'])
    mode = parser.parse_args().mode
    with (base / 'weights-r0.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        {'metadata': metadata, 'check-metadata': check_metadata,
         'weights': weights, 'check-weights': check_weights}[mode]()
