"""Refresh only evaluation ASR for unstarted exact Friday continuations."""
import base64
import copy
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from lifemate.run_io import atomic_json
from v22_assets import expand_assets
from v22_continue import refresh_evaluation_asr
from v22_jobs import digest, seal

bus = Path('outputs/handoff/v22')
load = lambda path: json.loads(Path(path).read_text())
manifest_path = bus / 'A7-friday-inputs.json'
manifest = load(manifest_path)
selected = load(bus / 'B2A.json')['asr_final']
claims = load('outputs/handoff/kaggle-claims.json')['claims']
stage = Path('work/v23a/friday-asr-refresh') / selected['sha256'][:16]
stage.mkdir(parents=True, exist_ok=True)
asr_path = stage / 'asr-selected.json'
if asr_path.exists():
    assert load(asr_path)['files_sha256'] == selected['files_sha256']
else:
    atomic_json(asr_path, selected)
reports = []
for arm, record in manifest['arms'].items():
    if record.get('segment_index') != 2:
        continue
    job = Path('kaggle/jobs') / record['job']
    assert not any(c['job'] == job.name for c in claims)
    assert not (Path('outputs/kaggle') / job.name / 'launch/push-attempt.json').exists()
    old = load(job / 'plan.local.json')
    assert digest((job / 'plan.local.json').read_bytes()) == record['control_sha256']
    if old['config']['evaluation_spec']['asr_sha256'] == selected['files_sha256']:
        print(json.dumps({'arm': arm, 'status': 'already_current'}), flush=True)
        continue
    shared = Path(record['asr_shared_assets'])
    new = refresh_evaluation_asr(old, asr_path, Path(selected['metadata_path']), shared)
    for key in ('arm', 'pool_pins', 'pools', 'planned_updates', 'charged_seconds', 'prior_probes', 'excluded_ancestry'):
        assert new['config'].get(key) == old['config'].get(key), key
    for key in ('init_spec', 'resume', 'hard_wall_seconds', 'friday_extra'):
        assert new.get(key) == old.get(key), key
    for name, pin in old['pins'].items():
        if name.startswith(('scripts/', 'src/', 'pools/')):
            assert new['pins'][name] == pin, name
    assert new['config']['evaluation_spec']['asr_sha256'] == selected['files_sha256']
    expand_assets(copy.deepcopy(new), shared)
    destination = stage / job.name
    assert not destination.exists(), 'Reconcile previous local preparation first'
    pre = seal(new, base64.b64decode(new['files']['scripts/v22_worker.py']), destination)
    receipt = {
        **load(job / 'cpu-preflight.json'), **pre, 'passed': True,
        'evaluation_only_refresh': True, 'asr_name': selected['name'],
        'asr_source_record_sha256': digest(asr_path.read_bytes()),
        'training_recipe_pools_code_unchanged': True,
    }
    atomic_json(destination / 'cpu-preflight.json', receipt)
    for name in ('input/v22-plan.zlib', 'input/v22-worker.py', 'kernel/notebook.ipynb', 'plan.local.json', 'preflight.json', 'cpu-preflight.json'):
        backup = destination / 'before-refresh' / name
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(job / name, backup)
        shutil.copyfile(destination / name, job / name)
    record.update(
        control_sha256=pre['plan_sha256'], status='ASR_REFRESH_LOCAL',
        shared_assets=new['external_assets'], asr_record=str(asr_path),
        asr_metadata=selected['metadata_path'], asr_name=selected['name'],
        asr_refreshed_at=datetime.now().astimezone().isoformat(),
    )
    atomic_json(manifest_path, manifest)
    reports.append({'arm': arm, 'job': job.name, 'asr': selected['name'], 'training_identity_unchanged': True, 'resume': new['resume'], 'plan_sha256': pre['plan_sha256']})
    print(json.dumps(reports[-1]), flush=True)
if reports:
    atomic_json(stage / 'receipt.json', {'session': 'A', 'time': datetime.now().astimezone().isoformat(), 'arms': reports, 'weights_downloaded': False, 'gpu_jobs_launched': 0})
