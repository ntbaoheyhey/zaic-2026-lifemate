"""Prepare B4 from the best public W-PM schedule; default is a CPU preview."""
import argparse
import ast
import base64
import hashlib
import json
import tempfile
from pathlib import Path

from kaggle_common import BUS, atomic_json, load, now, sha
from v22_asr_followup import (
    commands,
    final_continuation_command,
    first_stage_epochs,
    prepare,
)
from v22_asr_sanity import MANIFEST, verify

parser = argparse.ArgumentParser()
parser.add_argument('--prepare', action='store_true')
args = parser.parse_args()
bus = load(BUS/'B2A.json')
selected = bus['asr_final']
augmented = selected.get('variant') == 'C1b augmentation'
selected_epochs = (1, 2, 3, 4, 6) if augmented else (4, 6)
JOB = 'v23b-asr-all-wpm-aug-01' if augmented else 'v23b-asr-all-wpm-01'
if augmented:
    assert selected['epoch'] in selected_epochs, 'Require an eligible public-selected augmentation epoch'
    public = bus['asr_aug_dev_public']
    assert public['public_score'] is not None and public['public_score'] >= public['adoption_threshold']
    assert selected['public_file'] == public['file'] and selected['public_sha256'] == public['sha256']
elif bus.get('asr_wpm_public_best'):
    # B4 compares W-PM schedules even when W-PL is the shipping ASR.
    selected = bus['asr_wpm_public_best']
if selected['name'] != 'W-PM' or selected['epoch'] not in selected_epochs:
    selected = load(BUS/'asr-final-wpm-epoch4.json')
assert selected['name'] == 'W-PM' and selected['public_score'] >= 45.98
if selected['epoch'] == 6:
    assert selected['public_score'] >= 46.28
    if not augmented:
        public = bus['asr_epoch6_public']
        assert selected['public_score'] == public['public_score']
        assert selected['public_file'] == public['file']
        assert selected['public_sha256'] == public['sha256']
decision = {k: selected[k] for k in ['name', 'epoch', 'public_score', 'public_file', 'public_sha256', 'sha256', 'cer', 'revision']}
decision_sha = hashlib.sha256(json.dumps(decision, sort_keys=True).encode()).hexdigest()
recipe = {'candidate': 'W-PM', 'epochs': selected['epoch'], 'public_selected_epoch': selected['epoch'],
          'v23_all_train': True, 'promoted': True, 'revision': selected['revision'],
          'screen_cer': selected['cer'], 'batch_size': 4, 'world_size': 1,
          'decision_sha256': decision_sha,
          'eligibility': {k: selected[k] for k in ['repo', 'revision', 'licence', 'release_date']}}
augmentation_sources = None
if augmented:
    origin = Path('kaggle/jobs/v23b-asr-wpm-augmentation-01')
    pre = load(origin/'cpu-preflight.json')
    frozen = ''.join(load(origin/'kernel/notebook.ipynb')['cells'][0]['source'])
    payload = ast.literal_eval(next(n.value for n in ast.parse(frozen).body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'payload' for t in n.targets)))
    profile = {**pre['profile'], 'training_scope': 'ASR_ALL5036'}
    assert payload['profile'] == pre['profile']
    augmentation_sources = {name:base64.b64decode(payload['sources']['scripts/'+name]) for name in profile['files_sha256']}
    recipe.update(augmentation_profile=profile, augmentation_public_adopted=True)
if args.prepare:
    assert now().isoformat() >= '2026-11-14T07:05:00+07:00', 'B4 starts Saturday07:05'
    destination = Path('kaggle/jobs')/JOB
else:
    temporary = tempfile.TemporaryDirectory(dir='work/v23b')
    destination = Path(temporary.name)/'cpu-preview'
result = prepare(Path('.'), Path('kaggle/jobs/v22b-asr-whisper-small-01'), recipe, 'final', destination,
                 21600, public_root=Path.home()/'Downloads/train+public_test',
                 augmentation_sources=augmentation_sources)
manifest = destination/'input/public-sanity'/MANIFEST
verify(manifest.parent, sha(manifest))
nb = load(destination/'kernel/notebook.ipynb')
source = ''.join(nb['cells'][0]['source'])
compile(source, 'v23-b4', 'exec')
updates = ast.literal_eval(next(n.value for n in ast.parse(source).body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'updates' for t in n.targets)))
assert b'final_stage_continuation' in base64.b64decode(updates['scripts/v22_asr_train.py'])
assert b'read_final_stage' in base64.b64decode(updates['scripts/v22_asr_resume.py'])
stage = commands('train-root', recipe, 'final', 'output', 21600)[0][1]
assert stage[stage.index('--epochs')+1] == str(first_stage_epochs(recipe)) and '--resume-checkpoint' not in stage
assert 'public-sanity' not in ' '.join(stage)
if selected['epoch'] == 6:
    command, _ = final_continuation_command('train-root', 'output', recipe, 9000)
    assert '--final-stage-continuation' in command
result.update(authorization='USER-APPROVED v23-B', source_commit='5763d135', augmentation=augmented,
              all_train_clips=5036, selection=decision, public_training_audio=False,
              no_packaging=True, cpu_preflight_pass=True)
atomic_json(destination/'preflight.json', result)
atomic_json(destination/'selection.json', decision)
if not args.prepare:
    atomic_json(BUS/'v23-all-train-cpu-preview.json', {k: v for k, v in result.items() if k != 'source_dataset'})
    temporary.cleanup()
print(json.dumps({'status': 'PREPARED' if args.prepare else 'CPU_PREVIEW_PASS',
                  'selected_epochs': selected['epoch'], 'clips': 5036, 'public_sanity_clips': 20,
                  'hard_wall_seconds': 21600, 'actual_job_created': args.prepare, 'augmentation': augmented}))
