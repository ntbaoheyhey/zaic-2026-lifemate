"""Freeze C's paired context-bias dev probe and validate runtime-only inputs."""
import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from kaggle_common import BUS, atomic_json, load, locked, now, sha

JOB = 'v23b-c5-context534-01'
request = next(r for r in load(BUS/'C2B.json')['gpu_requests'] if r['id'] == 'C5-context-bias534-v1')
request = dict(request)
request['clips_sha256'] = request['inputs']['clips.jsonl']['sha256']
request['internal_budget_seconds'] = 1740
request['variants'] = ['off', 'context_bias']
assert request['leak_check'] == 'pass' and request['single_gpu']
assert request['wall_cap_seconds'] == 1800 and request['internal_budget_seconds'] == 1740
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
names = ['scripts/c_asr_decode_probe.py', 'scripts/c_asr_fixes.py', 'scripts/c_asr_common.py', 'scripts/asr_slot_audit.py', 'scripts/v22_asr_train.py']
names += [s for s in subprocess.check_output(['git', '-C', str(source), 'ls-tree', '-r', '--name-only', commit, 'src/lifemate'], text=True).splitlines() if s.endswith('.py')]
files = {name: subprocess.check_output(['git', '-C', str(source), 'show', commit+':'+name]) for name in names}
assert hashlib.sha256(files[request['entrypoint']]).hexdigest() == request['entrypoint_sha256']
files['scripts/v23_asr_inputs.py'] = Path('scripts/v23_asr_inputs.py').read_bytes()
e4 = load(BUS/'asr-final-wpm-epoch4.json')
assert e4['sha256'] == request['model_sha256']
payload = {'request':request, 'clips':base64.b64encode(clips.read_bytes()).decode(), 'manifest_sha256':load(BUS/'asr-data/manifest.json')['clips_sha256'], 'export_sha256':sha(e4['export_receipt']), 'model_files':e4['files_sha256'], 'sources':{name:base64.b64encode(data).decode() for name,data in files.items()}}
runtime = {}
for name, record in request['inputs'].items():
    path = Path(record['path'])
    assert sha(path) == record['sha256']
    runtime[name] = path.read_bytes()
payload['runtime_inputs'] = {name:base64.b64encode(raw).decode() for name,raw in runtime.items()}
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    for name, data in files.items():
        p = root/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
    for name, raw in runtime.items():
        (root/name).write_bytes(raw)
    argv = [sys.executable, str(root/request['entrypoint']), '--model', 'unused', '--model-sha256', request['model_sha256'], '--clips', str(root/'clips.jsonl'), '--samples', str(root/'samples.jsonl'), '--catalog', str(root/'train_tools_catalog.json'), str(root/'public_test_tools_catalog.json'), '--audio-root', 'unused', '--output', 'unused', '--flag', 'context_bias', '--paired-control', '--budget-seconds', '1740', '--dry-run']
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(root/'src'), str(root/'scripts')]))
    smoke = subprocess.run(argv, env=env, check=True, capture_output=True, text=True)
    assert json.loads(smoke.stdout)['gold_excluded']
code = Path('work/v23b/c5-context-worker.py').read_text().replace('PAYLOAD_LITERAL', repr(payload))
compile(code, JOB, 'exec')
job = Path('kaggle/jobs')/JOB
kernel = job/'kernel'; kernel.mkdir(parents=True, exist_ok=True)
assert not (Path('outputs/kaggle')/JOB/'launch/push-attempt.json').exists()
notebook = {'nbformat':4, 'nbformat_minor':5, 'metadata':{'kernelspec':{'name':'python3','language':'python','display_name':'Python 3'}}, 'cells':[{'cell_type':'code','id':'c5-context534','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(True)}]}
atomic_json(kernel/'notebook.ipynb', notebook)
record = {'passed':True, 'request':request['id'], 'leak_check':'pass', 'clips':534, 'sources':152, 'variants':request['variants'], 'gold_excluded':True, 'source_commit':commit, 'source_sha256':{name:hashlib.sha256(data).hexdigest() for name,data in files.items()}, 'clips_sha256':sha(clips), 'model_sha256':e4['sha256'], 'notebook_sha256':sha(kernel/'notebook.ipynb'), 'hard_wall_seconds':1800, 'internal_budget_seconds':1740, 'single_gpu':True, 'dry_run':json.loads(smoke.stdout)}
atomic_json(job/'cpu-preflight.json', record)
with locked(BUS/'B2C.json'):
    d = load(BUS/'B2C.json'); d['updated'] = now().isoformat()
    d.setdefault('requests',{})[request['id']] = {'status':'PREPARED_WAIT_B_ACCOUNT', 'leak_check':'pass', 'job':JOB, 'planned_account':'first idle B account after C1-fit300 and priority1 C1b-preproc534', 'output':request['output'], 'clips':534, 'variants':request['variants'], 'preflight':str(job/'cpu-preflight.json'), 'time':now().isoformat()}
    atomic_json(BUS/'B2C.json', d)
print(json.dumps({'job':JOB, 'status':'CPU_PASS', 'clips':534, 'variants':2, 'leak_check':'pass'}))
