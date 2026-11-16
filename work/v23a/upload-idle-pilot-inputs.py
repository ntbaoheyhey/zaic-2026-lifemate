"""Upload only missing sealed training assets, preserving private/group access."""
import argparse
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--manifest', default='A7-inputs.json')
p.add_argument('--arm', action='append', required=True)
a = p.parse_args()
source = Path('work/v22/upload-wave1-inputs.py').read_text()
prefix = source.split("\nshared = Path(prepared['shared_assets'])\n", 1)
assert len(prefix) == 2
exec(compile(prefix[0], 'existing-private-input-upload', 'exec'))
import runpy
api.upload_complete = runpy.run_path('work/v23a/chunked-upload.py')['upload_complete']
api.MAX_UPLOAD_RESUME_ATTEMPTS = 3
manifest_path = bus / a.manifest
manifest = load(manifest_path)
claims = load('outputs/handoff/kaggle-claims.json')['claims']
for arm in a.arm:
    record = manifest['arms'][arm]
    job = Path('kaggle/jobs') / record['job']
    assert not any(c['job'] == record['job'] for c in claims)
    assert not (Path('outputs/kaggle') / record['job'] / 'launch/push-attempt.json').exists()
    plan = load(job / 'plan.local.json')
    assert sha(job / 'plan.local.json') == record['control_sha256']
    shared = Path(record.get('asr_shared_assets', manifest.get('shared_assets', 'work/v22/wpm-eval/shared-assets')))
    required = {r['name']: r['sha256'] for r in plan['external_assets']}
    for name, pin in required.items():
        assert sha(shared / name) == pin
    sources, covered = [], set()
    old_sources = set(record.get('dataset_sources', [])[:-1])
    available = sorted(uploads['datasets'].values(), key=lambda r: r['ref'] not in old_sources)
    for candidate in available:
        matches = {name for name, pin in candidate['pins'].items() if required.get(name) == pin}
        if not candidate.get('verified_private_group') or not matches or matches & covered:
            continue
        sources.append(candidate['ref'])
        covered |= matches
    missing = sorted(set(required) - covered)
    if missing:
        sources.append(upload('v225-assets', [shared / name for name in missing]))
    control = upload('v225-' + arm.lower() + '-s' + str(record.get('segment_index', 1)), [job / 'input/v22-plan.zlib', job / 'input/v22-worker.py'])
    record.update(dataset_sources=sources + [control], status='PRIVATE_INPUTS_UPLOADED')
    record['private_inputs_updated_at'] = now()
    temporary = manifest_path.with_suffix('.tmp')
    temporary.write_text(json.dumps(manifest, indent=2) + '\n')
    temporary.replace(manifest_path)
    if plan['config'].get('noisy_pool_provenance', {}).get('name') == 'W-PM-crossfit':
        data_path = bus / 'datasets.json'
        data = load(data_path)
        assert data['asr']['name'] == 'W-PM-crossfit'
        by_ref = {r['ref']: r for r in uploads['datasets'].values()}
        for pool in ('NOISY_DEV', 'NOISY_ALL'):
            matching = [asset for asset in plan['external_assets'] if asset['name'].startswith('v22-assets-' + pool + '-')]
            if not matching: continue
            asset = matching[0]
            refs = [ref for ref in sources if by_ref[ref]['pins'].get(asset['name']) == asset['sha256']]
            assert len(refs) == 1 and data['pools'][pool]['training_sha256'] == plan['config']['pool_pins'][pool]
            data.setdefault('kaggle_noisy_inputs', {})[pool] = {
                'dataset_ref': refs[0], 'version': 1, 'private_group_verified': True,
                'asset': asset, 'rows': data['pools'][pool]['rows'],
                'training_sha256': data['pools'][pool]['training_sha256'], 'uploaded_at': now(),
            }
        temporary = data_path.with_suffix('.tmp')
        temporary.write_text(json.dumps(data, indent=2) + '\n')
        temporary.replace(data_path)
    print(json.dumps({'arm': arm, 'private_inputs_ready': True, 'new_assets': len(missing), 'gpu_jobs_launched': 0}), flush=True)
