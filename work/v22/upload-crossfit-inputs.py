"""Upload the new noisy assets and four unlaunched controls with existing privacy checks."""
from pathlib import Path

source = Path('work/v22/upload-wave1-inputs.py').read_text()
prefix = source.split("\nshared = Path(prepared['shared_assets'])\n", 1)
assert len(prefix) == 2
exec(compile(prefix[0], 'upload-wave1-verified-helpers', 'exec'))

arms = ['D5', 'D4i', 'F5', 'F4s']
assert prepared['crossfit_refresh']['changed_arms'] == arms
old_manifest = load('work/v22/wave1-crossfit/before-refresh/A7-inputs.json')
friday_pin = sha(bus / 'A7-friday-inputs.json')
assets = sorted(Path(prepared['shared_assets']).glob('v22-assets-NOISY_*.zlib'))
assert len(assets) == 2
noisy_source = upload('crossfit-noisy-pools', assets)
for arm in arms:
    record = prepared['arms'][arm]
    job = Path('kaggle/jobs') / record['job']
    assert sha(job / 'plan.local.json') == record['control_sha256']
    control = upload('crossfit-' + arm.lower() + '-control', [job / 'input/v22-plan.zlib', job / 'input/v22-worker.py'])
    record['dataset_sources'] = old_manifest['arms'][arm]['dataset_sources'][:3] + [noisy_source, control]
    if record['status'] != 'KERNEL_PREPARED':
        record['status'] = 'PRIVATE_INPUTS_UPLOADED'
    prepared['crossfit_refresh'].update(status='PRIVATE_INPUTS_UPLOADED', uploaded_at=now())
    path = bus / 'A7-inputs.json'
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(prepared, indent=2) + '\n')
    temporary.replace(path)
assert sha(bus / 'A7-friday-inputs.json') == friday_pin
print(json.dumps({'crossfit_arms_uploaded': arms, 'gpu_jobs_launched': 0}), flush=True)
