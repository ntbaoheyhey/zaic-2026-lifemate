import base64
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

repo = Path.cwd()
source = repo / '.worktrees/train'
sys.path[:0] = [str(source / 'scripts'), str(source / 'src')]
from v208_prepare import seal

load = lambda p: json.loads(Path(p).read_text())
sha = lambda b: hashlib.sha256(b).hexdigest()
old = repo / 'kaggle/jobs/v20-i20-tool-h50-01'
job = repo / 'kaggle/jobs/v20-i20-tool-h50-02'
assert not job.exists()
raw = (old / 'plan.local.json').read_bytes()
assert sha(raw) == load(old / 'preflight.json')['plan_sha256']
receipt = load(repo / 'outputs/kaggle/v20-i20-tool-h50-01/collected/collection.json')
assert receipt['remote_status'] == 'ERROR'
assert not (repo / 'outputs/kaggle/v20-i20-tool-h50-01/collected/input-provenance.json').exists()
plan = json.loads(raw)
files = {k: base64.b64decode(v) for k, v in plan['files'].items()}
assert {k: sha(v) for k, v in files.items()} == plan['pins']
config = json.loads(files['bundle/config.json'])
config['job'] = job.name
files['bundle/config.json'] = (json.dumps(config, indent=2) + '\n').encode()
files['scripts/v208_merge_worker.py'] = (source / 'scripts/v208_merge_worker.py').read_bytes()
changed = [k for k, v in files.items() if sha(v) != plan['pins'][k]]
assert set(changed) == {'bundle/config.json', 'scripts/v208_merge_worker.py'}
plan.update(job=job.name, files={k: base64.b64encode(v).decode() for k, v in files.items()}, pins={k: sha(v) for k, v in files.items()})
pre = seal(plan, files['scripts/v208_merge_worker.py'], job)
pre.update(training=False, baseline_inference_repeated=False, evaluation_samples=50, external_adapter=True)
(job / 'preflight.json').write_text(json.dumps(pre, indent=2) + '\n')
preflight = (repo / 'work/v2010-tool-transfer/preflight.py').read_text().replace('v20-i20-tool-h50-01', job.name)
check_path = repo / 'work/v2010-resume-0619/i20_retry_preflight.py'
check_path.write_text(preflight)
subprocess.run([sys.executable, str(check_path)], check=True)
harness = '''
import runpy, sys, types, json
from pathlib import Path
from unittest.mock import patch
root, worker, original_plan = map(Path, sys.argv[1:])
plan = json.loads(original_plan.read_text())
main = runpy.run_path(str(worker))['main']
def mapped(value):
 value = str(value)
 return root / value.removeprefix('/kaggle/') if value.startswith('/kaggle/') else Path(value)
main.__globals__['Path'] = mapped
sys.modules['huggingface_hub'] = types.SimpleNamespace(snapshot_download=None)
sys.modules['transformers'] = types.SimpleNamespace(AutoTokenizer=None)
def stop_at_download(spec, *args):
 import lifemate.run_io
 assert Path(lifemate.run_io.__file__).is_relative_to(root / 'temp' / plan['job'] / 'src')
 assert spec == plan['model']
 print('SEALED_WORKER_REACHED_PINNED_DOWNLOAD')
 raise SystemExit(0)
sys.modules['v20_model_download'] = types.SimpleNamespace(download_model=stop_at_download)
sys.argv = [str(worker), '--plan', str(original_plan)]
with patch('subprocess.run'): main()
raise AssertionError('Download boundary not reached')
'''
with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / 'working').mkdir()
    result = subprocess.run([sys.executable, '-I', '-S', '-c', harness, tmp, str(job / 'input/fit-worker.py'), str(job / 'plan.local.json')], cwd=tmp, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert 'SEALED_WORKER_REACHED_PINNED_DOWNLOAD' in result.stdout
cpu = load(job / 'cpu-preflight.json')
cpu['actual_worker_early_import_boundary'] = True
(job / 'cpu-preflight.json').write_text(json.dumps(cpu, indent=2) + '\n')
launch = (repo / 'work/v2010-tool-transfer/launch.py').read_text().replace('v20-i20-tool-h50-01', job.name).replace('work/v2010-tool-transfer/runtime-readiness.json', 'work/v2010-resume-0619/i20-retry-readiness.json')
(repo / 'work/v2010-resume-0619/launch_i20_retry.py').write_text(launch)
print(json.dumps({'job': job.name, 'changed': changed, 'exact_visible_input_preserved': True, 'actual_worker_early_import_boundary': True, 'gpu_hours': 0}))
