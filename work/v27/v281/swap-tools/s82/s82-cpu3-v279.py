"""Run the sealed image on three public inputs without networking or CUDA."""
import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[5]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s82', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]
import datetime
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from lifemate.run_io import atomic_json
from submission_format import public_inputs, read_rows, validate_rows
from v20_g1_evaluate import sha

assert datetime.datetime.now().astimezone() >= datetime.datetime.fromisoformat('2026-11-14T18:00:00+07:00'), 'S1 packaging starts18:00 VN'
assert datetime.datetime.now().astimezone() < datetime.datetime.fromisoformat('2026-11-16T22:00:00+07:00'), 'No rebuild after Monday22:00'

root = Path('outputs/release/v28-s82/final-build-v279').resolve()
load = lambda p: json.loads(Path(p).read_text())
receipt = root/'cpu3-receipt.json'
assert not receipt.exists(), 'Retain the existing smoke receipt'
built = load(root/'image.json')
release = load(root.parent/'context-v279/release.json')
assert sha(root.parent/'context-v279/release.json') == built['release_sha256']
assert release['status'] == 'sealed'
image_id = built['image_id']
inspect = json.loads(subprocess.check_output(['docker', 'image', 'inspect', image_id], text=True))[0]
assert inspect['Architecture'] == 'amd64' and inspect['Os'] == 'linux'
assert shutil.disk_usage(root).free/2**30 >= 80
destination = root/'cpu3'
destination.mkdir(exist_ok=False)
data = Path.home()/'Downloads/train+public_test'
ids, schema, catalog = public_inputs(data)
lock = Path('outputs/handoff/mac-model.lockdir')
lock.mkdir()
name = 'lifemate-v27-s82-cpu3'
now = lambda: datetime.datetime.now().astimezone().isoformat()
record = {'job': name, 'session': 'V27', 'pid': os.getpid(), 'started_at': now(), 'status': 'starting', 'image_id': image_id}
command = ['docker', 'run', '--name', name, '--platform', 'linux/amd64', '--network', 'none',
           '--mount', 'type=bind,src='+str(data)+',dst=/data,readonly',
           '--mount', 'type=bind,src='+str(destination)+',dst=/result',
           image_id, 'bash', '/code/predict.sh', '--split', 'public_test', '--limit', '3',
           '--cpu-smoke', '--cpu-watchdog', '7200']
child = None
try:
    atomic_json(lock/'owner.json', record)
    assert not Path('outputs/handoff/disk-cleanup.lockdir').exists()
    with (root/'cpu3.log').open('x') as log:
        child = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        record.update(status='running', worker_pid=child.pid, command=command)
        for p in [lock/'owner.json', Path('outputs/handoff/mac-model.json'), root/'cpu3-run.json']:
            atomic_json(p, record)
        print(json.dumps({'status':'RUNNING', 'container':name, 'samples':3, 'network':'none', 'cpu_watchdog':7200}), flush=True)
        started = time.monotonic()
        while child.poll() is None:
            assert time.monotonic()-started < 23000, 'Bounded CPU smoke exceeded its overall deadline'
            assert datetime.datetime.now().astimezone() < datetime.datetime.fromisoformat('2026-11-16T22:00:00+07:00'), 'Hard freeze reached'
            assert shutil.disk_usage(root).free/2**30 >= 80, 'Disk floor reached'
            try:
                child.wait(timeout=30)
            except subprocess.TimeoutExpired:
                pass
        assert child.returncode == 0, 'Container smoke failed; preserve cpu3.log and the stopped container'
    container = json.loads(subprocess.check_output(['docker','inspect',name],text=True))[0]
    atomic_json(root/'cpu3-container-inspect.json', container)
    assert container['Image'] == image_id
    assert container['HostConfig']['NetworkMode'] == 'none'
    assert any(m['Destination'] == '/data' and not m['RW'] for m in container['Mounts'])
    assert not container['State']['OOMKilled'] and container['State']['ExitCode'] == 0
    rows = read_rows(destination/'submission.jsonl')
    assert len(rows) == 3 and all(set(row) == {'id','tool_calls','state_hash','time'} and type(row['time']) is int and row['time'] >= 0 for row in rows)
    content = [{k:v for k,v in row.items() if k != 'time'} for row in rows]
    validation = validate_rows(content, ids[:3], schema, catalog)
    with (root/'cpu3-kit.log').open('x') as kit_log:
        subprocess.run([sys.executable,'-m','zaic_tools','--split','public_test','--root',str(data),'--validate',str(destination/'submission.jsonl')], cwd=data/'public_test', stdout=kit_log, stderr=subprocess.STDOUT, check=True, timeout=120)
    traces = read_rows(destination/'submission.traces.jsonl')
    assert [r['id'] for r in traces] == ids[:3]
    assert not any(r.get('execution_error') or r.get('timed_out') for r in traces)
    assert all(r.get('actual_calls_complete') and r.get('state_hash_known') and r.get('environment_owner')=='parent' for r in traces)
    run = load(destination/'submission.run.json')
    assert run['cpu_smoke'] is True and run['cpu_watchdog'] == 7200
    for index,row in enumerate(rows):
        outcome = load(destination/'submission.watchdog'/f'{index:06d}'/'outcome.json')
        env = load(destination/'submission.watchdog'/f'{index:06d}'/'environment.json')
        assert content[index] == outcome['prediction'] == env['prediction'] and not env['pending']
        assert row['time'] == int(traces[index]['elapsed_seconds']*1000)
    record.update(status='PASS', finished_at=now(), samples=3, network='none', cpu_watchdog=7200,
                  gpu_timing_claim=False, model_load_and_samples_real=True,
                  validation=validation, prediction_sha256=sha(destination/'submission.jsonl'),
                  trace_sha256=sha(destination/'submission.traces.jsonl'), release_sha256=built['release_sha256'],
                  elapsed_seconds=[r['elapsed_seconds'] for r in traces], log_sha256=sha(root/'cpu3.log'))
    atomic_json(receipt, record)
    subprocess.run(['docker','rm',name],check=True,stdout=subprocess.DEVNULL)
    print(json.dumps({k:record[k] for k in ('status','samples','network','cpu_watchdog','elapsed_seconds','prediction_sha256')}),flush=True)
except BaseException as error:
    record.update(status='FAILED', finished_at=now(), error_type=type(error).__name__, error=str(error))
    if child is not None and child.poll() is None:
        subprocess.run(['docker','stop','--time','5',name],check=False,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        child.wait(timeout=30)
    raise
finally:
    atomic_json(root/'cpu3-run.json',record)
    owner=load(lock/'owner.json')
    assert owner['pid']==os.getpid() and owner['job']==name
    atomic_json(Path('outputs/handoff/mac-model.json'),{**record,'status':'released'})
    (lock/'owner.json').unlink()
    lock.rmdir()
