"""Reseal unlaunched noisy arms with crossfit pools and the tested code snapshot."""
import base64
import copy
import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path[:0] = ['scripts', 'src']
from v22_assets import externalize, expand_assets
from v22_jobs import seal
from v22_training import epoch_rows, planned_updates
from lifemate.run_io import atomic_json

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
bus = Path('outputs/handoff/v22')
manifest = load(bus / 'A7-inputs.json')
datasets = load(bus / 'datasets.json')
assert datasets['asr']['crossfit_ready']
assert not (bus / 'A7.done').exists() and (bus / 'A6.dropped').exists()
arms = ['D5', 'D4i', 'F5', 'F4s']
claims = load('outputs/handoff/kaggle-claims.json')['claims']
friday_hash = sha(bus / 'A7-friday-inputs.json')
unchanged = {arm: copy.deepcopy(record) for arm, record in manifest['arms'].items() if arm not in arms}
old_shared = Path(manifest['shared_assets'])
root = Path('work/v22/wave1-crossfit')
shared, archive = root / 'shared-assets', root / 'before-refresh'
shared.mkdir(parents=True, exist_ok=False)
archive.mkdir()
atomic_json(archive / 'A7-inputs.json', manifest)
for path in old_shared.glob('*.zlib'):
    if not path.name.startswith(('v22-assets-NOISY_DEV-', 'v22-assets-NOISY_ALL-')):
        os.link(path, shared / path.name)
assets = {}
for name in ('NOISY_DEV', 'NOISY_ALL'):
    info = datasets['pools'][name]
    content = Path(info['training']).read_bytes()
    assert hashlib.sha256(content).hexdigest() == info['training_sha256']
    filename = 'pools/' + name + '.jsonl'
    partial = {'files': {filename: base64.b64encode(content).decode()}, 'pins': {filename: info['training_sha256']}}
    assets[name] = externalize(partial, shared)['external_assets'][0]
checks = []
for arm in arms:
    record = manifest['arms'][arm]
    job = record['job']
    assert not record.get('friday_manifest') and not any(c['job'] == job for c in claims)
    folder = Path('kaggle/jobs') / job
    assert sha(folder / 'plan.local.json') == record['control_sha256']
    assert not (Path('outputs/kaggle') / job / 'launch/push-attempt.json').exists()
    old = load(folder / 'plan.local.json')
    plan = copy.deepcopy(old)
    noisy = next(name for name in plan['config']['pool_pins'] if name.startswith('NOISY_'))
    pin = datasets['pools'][noisy]['training_sha256']
    plan['config']['pool_pins'][noisy] = pin
    plan['pins']['pools/' + noisy + '.jsonl'] = pin
    plan['external_assets'] = [assets[noisy] if a['name'].startswith('v22-assets-' + noisy + '-') else a for a in plan['external_assets']]
    assert plan['config']['arm'] == old['config']['arm']
    assert plan['init_spec'] == old['init_spec']
    assert {k: v for k, v in plan['pins'].items() if not k.startswith('pools/')} == {k: v for k, v in old['pins'].items() if not k.startswith('pools/')}
    expanded = expand_assets(plan, shared)
    pools = {name: [json.loads(line) for line in base64.b64decode(expanded['files']['pools/' + name + '.jsonl']).splitlines()] for name in plan['config']['pool_pins']}
    epoch = epoch_rows(plan['config']['arm'], pools, 0, set(datasets['excluded_ancestry']))
    updates = planned_updates(plan['config']['arm'], pools, set(datasets['excluded_ancestry']))
    assert updates == old['config']['planned_updates']
    old_cpu = load(folder / 'cpu-preflight.json')
    source_hash = hashlib.sha256(json.dumps([(r['dataset'], r['id']) for r in epoch]).encode()).hexdigest()
    assert source_hash == old_cpu['training_sources_sha256'] and len(epoch) == old_cpu['training_rows_per_epoch']
    worker = base64.b64decode(plan['files']['scripts/v22_worker.py'])
    staged = root / job
    pre = seal(plan, worker, staged)
    cpu = {**old_cpu, **pre, 'training_pool_pins': plan['config']['pool_pins'], 'crossfit_transcripts_sha256': datasets['crossfit_refresh']['transcripts_sha256'], 'asr_training_source': 'ASR2 deployment-crossfit', 'passed': True}
    atomic_json(staged / 'cpu-preflight.json', cpu)
    for path in folder.rglob('*'):
        if path.is_file():
            saved = archive / job / path.relative_to(folder)
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_bytes(path.read_bytes())
    record.update(control_sha256=sha(staged / 'plan.local.json'), pool_pins=plan['config']['pool_pins'], shared_assets=plan['external_assets'], status='INPUTS_PREPARED_CROSSFIT', training_transcripts='ASR2 deployment-crossfit', crossfit_transcripts_sha256=datasets['crossfit_refresh']['transcripts_sha256'])
    for key in ('dataset_sources', 'kernel_sources'):
        record.pop(key, None)
    checks.append({'arm': arm, 'job': job, 'account': record['account'], 'same_recipe_and_schedule': True, 'same_ordered_training_sources': True, 'same_training_and_inference_code': True, 'rows_per_epoch': len(epoch), 'planned_updates': updates, 'cpu_passed': True})
    del expanded, pools, epoch
    print(json.dumps(checks[-1]), flush=True)
for check in checks:
    job = check['job']
    folder, staged = Path('kaggle/jobs') / job, root / job
    for name in ('input/v22-plan.zlib', 'input/v22-worker.py', 'kernel/notebook.ipynb', 'plan.local.json', 'preflight.json', 'cpu-preflight.json'):
        (folder / name).write_bytes((staged / name).read_bytes())
assert sha(bus / 'A7-friday-inputs.json') == friday_hash
assert all(manifest['arms'][arm] == record for arm, record in unchanged.items())
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
manifest.update(shared_assets=str(shared), crossfit_updated_at=stamp, transcripts='Fresh D5/D4i/F5/F4s: ASR2 crossfit; Friday four: exact Zipformer resume; D1/D2 clean only')
manifest['crossfit_refresh'] = {'status': 'CPU_PREPARED_UPLOAD_PENDING', 'time': stamp, 'changed_arms': arms, 'unchanged_arms': list(unchanged), 'transcripts_sha256': datasets['crossfit_refresh']['transcripts_sha256'], 'friday_manifest_sha256': friday_hash, 'gpu_jobs_launched': 0}
atomic_json(bus / 'A7-crossfit-checks.json', {'time': stamp, 'passed': True, 'arms': checks, 'friday_inputs_unchanged': True, 'code_checks': 'A7-checks.json; all pinned code unchanged', 'gpu_jobs_launched': 0})
atomic_json(bus / 'A7-inputs.json', manifest)
print(json.dumps({'status': 'CROSSFIT_CONTROLS_PREPARED', 'arms': arms, 'gpu_jobs_launched': 0}), flush=True)
