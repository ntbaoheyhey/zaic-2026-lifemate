"""Freeze C's seven-variant dev probe and validate runtime-only inputs."""
import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from kaggle_common import BUS, atomic_json, load, locked, now, sha

JOB = 'v23b-c1b-preproc534-01'
request = next(r for r in load(BUS/'C2B.json')['gpu_requests'] if r['id'] == 'C1b-preproc534-v1')
assert request['leak_check'] == 'pass' and request['single_gpu']
assert request['wall_cap_seconds'] == 3600 and request['internal_budget_seconds'] == 3300
clips = Path(request['clip_list'])
assert sha(clips) == request['clips_sha256']
rows = [json.loads(s) for s in clips.read_text().splitlines()]
dev = {r['clip']: r for r in map(json.loads, (BUS/'asr-data/asr_dev.jsonl').read_text().splitlines())}
assert len(rows) == len(dev) == 534 and {r['clip'] for r in rows} == set(dev)
assert len({r['source_id'] for r in rows}) == 152
for row in rows:
    assert set(row) == {'clip', 'source_id', 'turn'}
    assert row == {k: dev[row['clip']][k] for k in row}
    assert dev[row['clip']]['split'] == 'ASR_DEV'
source, commit = Path('../c-asr'), request['commit']
names = ['scripts/c_audio_preproc_probe.py', 'scripts/c_audio_preproc.py', 'scripts/c_asr_common.py', 'scripts/asr_slot_audit.py', 'scripts/v22_asr_train.py']
names += [s for s in subprocess.check_output(['git', '-C', str(source), 'ls-tree', '-r', '--name-only', commit, 'src/lifemate'], text=True).splitlines() if s.endswith('.py')]
files = {name: subprocess.check_output(['git', '-C', str(source), 'show', commit+':'+name]) for name in names}
assert hashlib.sha256(files[request['entrypoint']]).hexdigest() == request['entrypoint_sha256']
files['scripts/v23_asr_inputs.py'] = Path('scripts/v23_asr_inputs.py').read_bytes()
e4 = load(BUS/'asr-final-wpm-epoch4.json')
assert e4['sha256'] == request['model_sha256']
payload = {'request':request, 'clips':base64.b64encode(clips.read_bytes()).decode(), 'manifest_sha256':load(BUS/'asr-data/manifest.json')['clips_sha256'], 'export_sha256':sha(e4['export_receipt']), 'model_files':e4['files_sha256'], 'sources':{name:base64.b64encode(data).decode() for name,data in files.items()}}
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    for name, data in files.items():
        p = root/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
    (root/'clips.jsonl').write_bytes(clips.read_bytes())
    argv = [sys.executable, str(root/request['entrypoint']), '--model', 'unused', '--model-sha256', request['model_sha256'], '--clips', str(root/'clips.jsonl'), '--clips-sha256', request['clips_sha256'], '--audio-root', 'unused', '--output', 'unused', '--audio-preproc', 'all', '--budget-seconds', '3300', '--dry-run']
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(root/'src'), str(root/'scripts')]))
    smoke = subprocess.run(argv, env=env, check=True, capture_output=True, text=True)
    assert json.loads(smoke.stdout)['gold_excluded']
code = Path('work/v23b/c1b-preproc-worker.py').read_text().replace('PAYLOAD_LITERAL', repr(payload))
compile(code, JOB, 'exec')
job = Path('kaggle/jobs')/JOB
kernel = job/'kernel'; kernel.mkdir(parents=True, exist_ok=True)
assert not (Path('outputs/kaggle')/JOB/'launch/push-attempt.json').exists()
notebook = {'nbformat':4, 'nbformat_minor':5, 'metadata':{'kernelspec':{'name':'python3','language':'python','display_name':'Python 3'}}, 'cells':[{'cell_type':'code','id':'c1b-preproc534','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(True)}]}
atomic_json(kernel/'notebook.ipynb', notebook)
record = {'passed':True, 'request':request['id'], 'leak_check':'pass', 'clips':534, 'sources':152, 'variants':request['variants'], 'gold_excluded':True, 'source_commit':commit, 'source_sha256':{name:hashlib.sha256(data).hexdigest() for name,data in files.items()}, 'clips_sha256':sha(clips), 'model_sha256':e4['sha256'], 'notebook_sha256':sha(kernel/'notebook.ipynb'), 'hard_wall_seconds':3600, 'internal_budget_seconds':3300, 'single_gpu':True, 'dry_run':json.loads(smoke.stdout)}
atomic_json(job/'cpu-preflight.json', record)
with locked(BUS/'B2C.json'):
    d = load(BUS/'B2C.json'); d['updated'] = now().isoformat()
    d.setdefault('requests',{})[request['id']] = {'status':'PREPARED_WAIT_B_ACCOUNT', 'leak_check':'pass', 'job':JOB, 'planned_account':'acc20 immediately after C1-fit300; earlier B account if free', 'output':request['output'], 'clips':534, 'variants':request['variants'], 'preflight':str(job/'cpu-preflight.json'), 'time':now().isoformat()}
    atomic_json(BUS/'B2C.json', d)
print(json.dumps({'job':JOB, 'status':'CPU_PASS', 'clips':534, 'variants':7, 'leak_check':'pass'}))
