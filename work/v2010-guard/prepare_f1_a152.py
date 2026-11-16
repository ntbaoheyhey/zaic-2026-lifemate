"""Prepare F1 A152 only after the actual retained CUDA startup passes."""
import base64
import hashlib
import json
import sys
import tempfile
import subprocess
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from v208_prepare_g1_eval import seal
from v20_g1_evaluate import evaluation_rows

load = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
output = Path('kaggle/jobs/v20-f1-a152-01')
assert not output.exists()
startup_job = 'v20-f1-audio-startup-02'
startup_plan_path = Path('kaggle/jobs') / startup_job / 'plan.local.json'
startup_plan = load(startup_plan_path)
startup_root = Path('outputs/kaggle') / startup_job / 'collected'
startup = load(startup_root / 'startup.json')
collection = load(startup_root / 'collection.json')
assert collection['cap_pass'] and collection['job'] == startup_job
assert collection['files_sha256']['startup.json'] == sha(startup_root / 'startup.json')
assert startup['status'] == 'PASS_AUDIO_STARTUP' and startup['samples'] == 0
assert startup['plan_sha256'] == sha(startup_plan_path)
assert startup['sample_cache_enabled'] and startup['merge_receipt']['unchanged']
assert startup['llm_parameters'] < 5_000_000_000 and startup['combined_parameters'] < 6_000_000_000
fit = load('outputs/handoff/v20/f1-i10-eval-01-verdict/report.json')
assert fit['status'] == 'PASS' and fit['epoch'] == 6
spec = json.loads(base64.b64decode(startup_plan['files']['spec.json']))
assert spec['adapter_sha256'] == fit['checkpoint_adapter_sha256']
bundle = Path('outputs/handoff/v20/g1-evaluation-input-01')
evaluation_rows(bundle, 'audio', spec)
files = {name: base64.b64decode(value) for name, value in startup_plan['files'].items() if name.startswith(('scripts/', 'src/', 'asr/')) or name == 'spec.json'}
files['scripts/v208_g1_eval_worker.py'] = Path('scripts/v208_g1_eval_worker.py').read_bytes()
files['scripts/v20_model_download.py'] = Path('scripts/v20_model_download.py').read_bytes()
manifest = load(bundle / 'manifest.json')
for name, expected in manifest['files_sha256'].items():
    path = (bundle / name).resolve()
    assert path.is_relative_to(bundle.resolve()) and sha(path) == expected
    files['g1-evaluation/' + name] = path.read_bytes()
files['g1-evaluation/manifest.json'] = (bundle / 'manifest.json').read_bytes()
for name, content in files.items():
    if name.endswith('.py'):
        compile(content, name, 'exec')
with tempfile.TemporaryDirectory() as directory:
    stage = Path(directory)
    for name, content in files.items():
        if name.startswith(('scripts/', 'src/')):
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    code = 'import sys;sys.path[:0]=' + repr([str(stage / 'scripts'), str(stage / 'src')]) + ';from v208_g1_eval_worker import evaluation_modes;from v20_g1_evaluate import G1AudioSample;from v20_model_download import download_model'
    result = subprocess.run([sys.executable, '-c', code], cwd=stage, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
plan = {key: startup_plan[key] for key in ('model', 'packages', 'template_sha256')}
plan.update(job=output.name, parent_job='v20-f1-b-01', authorization='USER-APPROVED v20.10', training=False, audio_only=True, evaluation_labels_uploaded=False, final_states_uploaded=False, panels={'A152': 152}, hard_wall_seconds=7200, startup_receipt_sha256=sha(startup_root / 'startup.json'), fit_verdict_sha256=sha('outputs/handoff/v20/f1-i10-eval-01-verdict/report.json'), files={name: base64.b64encode(content).decode() for name, content in files.items()}, pins={name: hashlib.sha256(content).hexdigest() for name, content in files.items()})
preflight = seal(plan, Path('scripts/v208_g1_eval_worker.py').read_bytes(), output)
preflight.update(arm='F1-A152', worker_file='eval-worker.py', required_quota_hours=2)
(output / 'preflight.json').write_text(json.dumps(preflight, indent=2) + '\n')
(output / 'cpu-preflight.json').write_text(json.dumps({'passed': True, 'samples': 152, 'gold_repeated': False, 'startup_pass_verified': True, 'fit_pass_verified': True, 'isolated_imports': True, 'fixed_audio_bundle_hashes': True}, indent=2) + '\n')
print(json.dumps({'job': output.name, 'samples': 152, 'cap_hours': 2, 'pins': len(files), 'passed': True}))
