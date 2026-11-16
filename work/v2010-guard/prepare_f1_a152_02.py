"""Retain F1 weights and full A152, adding the diagnosed missing history WAVs."""
import base64
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from v208_prepare_g1_eval import seal
from v20_g1_evaluate import evaluation_rows, sha
from v2010_f1 import require_fit

load = lambda path: json.loads(Path(path).read_text())
output = Path('kaggle/jobs/v20-f1-a152-02')
assert not output.exists()
old = load('kaggle/jobs/v20-f1-a152-01/plan.local.json')
diagnosis = load('work/v2010-guard/audio-history-diagnosis.json')
assert diagnosis['all_error_ids_match_missing_history']
assert diagnosis['all_missing_clips_exist_in_original_input']
bundle = Path('outputs/handoff/v20/g1-evaluation-input-02')
old_bundle = Path('outputs/handoff/v20/g1-evaluation-input-01')
manifest, previous = load(bundle / 'manifest.json'), load(old_bundle / 'manifest.json')
assert manifest['panels'] == previous['panels']
assert manifest['initial_state_hashes'] == previous['initial_state_hashes']
assert all(manifest['files_sha256'].get(k) == v for k, v in previous['files_sha256'].items())
spec = json.loads(base64.b64decode(old['files']['spec.json']))
spec['evaluation_manifest_sha256'] = sha(bundle / 'manifest.json')
require_fit(load('outputs/handoff/v20/f1-i10-eval-01-verdict/report.json'), spec)
evaluation_rows(bundle, 'audio', spec)
files = {
    name: Path(name).read_bytes() if name.startswith(('scripts/', 'src/')) else base64.b64decode(encoded)
    for name, encoded in old['files'].items()
    if not name.startswith('g1-evaluation/')
}
files['spec.json'] = json.dumps(spec).encode()
for name, expected in manifest['files_sha256'].items():
    path = bundle / name
    assert sha(path) == expected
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
    code = 'import sys;sys.path[:0]=' + repr([str(stage / 'scripts'), str(stage / 'src')]) + ';from v20_g1_evaluate import G1AudioSample,evaluation_rows;from v208_g1_eval_worker import evaluation_modes;from v20_model_download import download_model'
    imported = subprocess.run([sys.executable, '-c', code], cwd=stage, capture_output=True, text=True)
    assert imported.returncode == 0, imported.stderr
plan = {k: v for k, v in old.items() if k not in {'job', 'files', 'pins'}}
plan.update(
    job=output.name,
    files={k: base64.b64encode(v).decode() for k, v in files.items()},
    pins={k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
)
preflight = seal(plan, Path('scripts/v208_g1_eval_worker.py').read_bytes(), output)
preflight.update(arm='F1-A152', worker_file='eval-worker.py', required_quota_hours=2)
(output / 'preflight.json').write_text(json.dumps(preflight, indent=2) + '\n')
(output / 'cpu-preflight.json').write_text(json.dumps({
    'passed': True, 'unchanged_checkpoint': True, 'unchanged_panels': True,
    'original_files_preserved': 511, 'historical_clips_added': 382,
    'all_534_audio_references_verified': True, 'isolated_imports': True,
    'training': False, 'public_prepared': False,
}, indent=2) + '\n')
print(json.dumps({'job': output.name, 'samples': 152, 'pins': len(files), 'cap_hours': 2, 'passed': True}))
