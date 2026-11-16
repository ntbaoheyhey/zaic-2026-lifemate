"""Re-pin all prepared, unlaunched noisy controls when W-PM views are available."""
import base64
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from v22_assets import expand_assets
from v22_jobs import seal
from v22_noisy_switch import refresh_noisy_pools, replacements_from_manifest
from v22_training import sha
from lifemate.run_io import atomic_json

load = lambda p: json.loads(Path(p).read_text())
bus = Path('outputs/handoff/v22')
wpm = load(bus / 'B2A.json').get('crossfit_transcripts_wpm', {})
datasets = load(bus / 'datasets.json')
if wpm.get('status') != 'READY' or datasets['asr']['name'] != 'W-PM-crossfit':
    print(json.dumps({'status': 'NOT_READY', 'launches_must_not_wait': True}))
    raise SystemExit(0)
assert list(datasets['asr']['files'].values()) == [wpm['transcripts_sha256']]
claims = load('outputs/handoff/kaggle-claims.json')['claims']
shared = Path('work/v22/wpm-eval/shared-assets')
shared.mkdir(parents=True, exist_ok=True)
for directory in ('work/v22/wave1/shared-assets', 'work/v22/wave1-batched/shared-assets', 'work/v22/wave1-crossfit/shared-assets'):
    for source in Path(directory).glob('*.zlib'):
        dest = shared / source.name
        if not dest.exists(): os.link(source, dest)
        else: assert sha(dest) == sha(source)
reports = []
for filename in ('A7-inputs.json',):  # Friday exact resumes retain original pool pins.
    manifest_path = bus / filename
    manifest = load(manifest_path)
    for arm, record in manifest['arms'].items():
        if filename == 'A7-inputs.json' and arm not in {'D1', 'D2', 'D5', 'D4i', 'F4w', 'F4-lr-half'}:
            continue
        job = Path('kaggle/jobs') / record['job']
        if any(c['job'] == record['job'] for c in claims): continue
        if (Path('outputs/kaggle') / record['job'] / 'launch/push-attempt.json').exists(): continue
        old = load(job / 'plan.local.json')
        assert sha(job / 'plan.local.json') == record['control_sha256']
        replacements = replacements_from_manifest(Path.cwd(), datasets, old['config']['arm'])
        if not replacements: continue
        new = refresh_noisy_pools(old, replacements, shared, provenance=datasets['asr'])
        if new == old: continue
        assert new['config']['arm'] == old['config']['arm']
        assert new['config']['planned_updates'] == old['config']['planned_updates']
        assert new['init_spec'] == old['init_spec'] and new['hard_wall_seconds'] == old['hard_wall_seconds']
        expand_assets(new, shared)
        stage = Path('work/v22/wpm-noise') / wpm['transcripts_sha256'][:12] / record['job']
        assert not stage.exists()
        pre = seal(new, base64.b64decode(new['files']['scripts/v22_worker.py']), stage)
        cpu = {**load(job / 'cpu-preflight.json'), **pre, 'passed': True,
               'training_pool_pins': new['config']['pool_pins'],
               'noisy_pool_transition': new['config'].get('noisy_pool_transition'),
               'training_noise': 'W-PM-crossfit', 'code_checks': 'outputs/handoff/v22/A7-v225-checks.json'}
        atomic_json(stage / 'cpu-preflight.json', cpu)
        backup = stage / 'before-refresh'
        for name in ('input/v22-plan.zlib', 'input/v22-worker.py', 'kernel/notebook.ipynb', 'plan.local.json', 'preflight.json', 'cpu-preflight.json'):
            dest = backup / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(job / name, dest)
            shutil.copyfile(stage / name, job / name)
        record.update(control_sha256=pre['plan_sha256'], status='WPM_NOISE_LOCAL',
                      shared_assets=new['external_assets'], asr_shared_assets=str(shared),
                      training_noise='W-PM-crossfit', noisy_pool_transition=cpu['noisy_pool_transition'])
        reports.append({'arm': arm, 'job': record['job'], 'manifest': filename,
                        'pool_pins': new['config']['pool_pins'], 'plan_sha256': pre['plan_sha256']})
        atomic_json(manifest_path, manifest)
record = {'time': datetime.now().astimezone().isoformat(), 'changed': reports,
          'running_segments_unchanged': True, 'gpu_jobs_launched': 0}
atomic_json(bus / 'A7-wpm-noise-refresh.json', record)
print(json.dumps({'status': 'CPU_PREPARED', 'changed_arms': [r['arm'] for r in reports], 'gpu_jobs_launched': 0}), flush=True)
