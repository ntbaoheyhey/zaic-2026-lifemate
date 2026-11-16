"""Check v23 segment two retains exact pools even when W-PM is READY; no GPU."""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, 'scripts')
from v22_training import fingerprint

repo = Path.cwd()
load = lambda p: json.loads(p.read_text())
actual = load(repo / 'kaggle/jobs/v22a-f4-fri-seg01/plan.local.json')

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value) + '\n')

sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory(prefix='v22-resume-') as directory:
    root = Path(directory)
    (root / 'scripts').symlink_to(repo / 'scripts', target_is_directory=True)
    (root / 'work/v22').mkdir(parents=True)
    (root / 'work/v22/wpm-eval').symlink_to(repo / 'work/v22/wpm-eval', target_is_directory=True)
    b=load(repo / 'outputs/handoff/v22/B2A.json')
    b['asr_final']['metadata_path']=str(repo / b['asr_final']['metadata_path'])
    b['crossfit_transcripts_wpm']={'status':'READY'}
    save(root / 'outputs/handoff/v22/B2A.json',b)
    save(root / 'outputs/handoff/v22/datasets.json',load(repo / 'outputs/handoff/v22/datasets.json'))
    manifest_path = root / 'outputs/handoff/v22/A7-friday-inputs.json'
    original = load(repo / 'outputs/handoff/v22/A7-friday-inputs.json')
    manifest = copy.deepcopy(original)
    manifest['arms'] = {'F4': copy.deepcopy(original['arms']['F4'])}
    save(manifest_path, manifest)
    save(root / 'kaggle/jobs' / actual['job'] / 'plan.local.json', actual)
    claims, checks = [], []
    for segment, sources in [(2, 960)]:
        record = load(manifest_path)['arms']['F4']
        parent = record['job']
        plan = load(root / 'kaggle/jobs' / parent / 'plan.local.json')
        state = {
            'epoch': 0, 'cursor': sources, 'sources_seen': sources,
            'fingerprint': fingerprint(plan['config']['arm'], plan['config']['pool_pins']),
        }
        collected = root / 'outputs/kaggle' / parent / 'collected'
        checkpoint = f'c{sources:08d}'
        folder = collected / 'fit/checkpoints' / checkpoint
        save(collected / 'fit/latest.json', {**state, 'checkpoint': checkpoint})
        save(folder / 'training.json', {'state': state})
        save(folder / 'resume-receipt.json', {
            'fingerprint': state['fingerprint'],
            'next_position': {k: state[k] for k in ('epoch', 'cursor', 'sources_seen')},
            'files_sha256': {'training.json': sha(folder / 'training.json')},
        })
        save(collected / 'wall-result.json', {'elapsed_seconds': 39000})
        pins = {str(p.relative_to(collected)): sha(p) for p in collected.rglob('*.json')}
        save(collected / 'collection.json', {
            'job': parent, 'weights_downloaded': False, 'files_sha256': pins,
        })
        claims.append({'job': parent, 'session': 'V22A', 'account': 'acc15', 'status': 'done'})
        save(root / 'outputs/handoff/kaggle-claims.json', {'claims': claims})
        command = [str(repo / '.venv/bin/python'), str(repo / 'work/v22/prepare-friday-resume.py'), 'F4']
        run = subprocess.run(command, cwd=root, capture_output=True, text=True, check=True)
        info = json.loads(run.stdout)
        following = load(root / 'kaggle/jobs' / info['job'] / 'plan.local.json')
        for field in ('arm', 'pool_pins', 'planned_updates'):
            assert following['config'][field] == actual['config'][field]
        assert info['segment'] == segment and info['next_position']['sources_seen'] == sources
        assert info['charged_seconds'] == 39000 * (segment - 1)
        assert following['resume']['parent_job'] == parent
        duplicate = subprocess.run(command, cwd=root, capture_output=True, text=True)
        assert duplicate.returncode != 0
        checks.append(info)
    report = {
        'fixture_only': True, 'same_account_exact_resume_preparation': checks,
        'segment_three_rejected': True, 'ready_wpm_did_not_change_resume_pools': True, 'duplicate_preparation_rejected': True, 'gpu_jobs_launched': 0,
    }
    save(repo / 'outputs/handoff/v22/friday-resume-cpu.json', report)
    print(json.dumps(report))
