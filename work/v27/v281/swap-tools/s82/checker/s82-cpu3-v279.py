"""Independently replay s82 CPU3 calls and verify its restored VM and exact image."""
import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[6]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s82', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]
import json
import hashlib
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[6]
sys.path.insert(0,str(repo/'src'))
from lifemate.data import load_runtime, read_jsonl

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
root = repo/'outputs/release/v28-s82/final-build-v279'
context = root.parent/'context-v279'
bus = repo/'outputs/handoff/v22'
target = bus/'C/v27C-s82-cpu3-independent-review.json'
assert not target.exists()
kit = Path.home()/'Downloads/train+public_test'
receipt = load(root/'cpu3-receipt.json')
seal = load(bus/'C/v27C-s82-seal-v279.json')
assert seal['verdict'] == 'GO' and seal['release_sha256'] == sha(context/'release.json')
assert load(context/'release.json')['status'] == 'sealed'
built = load(root/'image.json')
image = json.loads(subprocess.check_output(['docker','image','inspect',built['image_id']]))[0]
assert receipt['image_id'] == image['Id'] == built['image_id']
assert receipt['release_sha256'] == built['release_sha256'] == seal['release_sha256']
assert receipt['status'] == 'PASS'
for name,key in [('cpu3.log','log_sha256'),('cpu3/submission.jsonl','prediction_sha256'),('cpu3/submission.traces.jsonl','trace_sha256')]:
    assert sha(root/name) == receipt[key]
rows = read_jsonl(root/'cpu3/submission.jsonl')
traces = read_jsonl(root/'cpu3/submission.traces.jsonl')
ids = [r['id'] for r in read_jsonl(kit/'public_test/public_test.jsonl')[:3]]
assert len(rows) == len(traces) == len(ids) == 3
assert [r['id'] for r in rows] == [r['id'] for r in traces] == ids
run = load(root/'cpu3/submission.run.json')
assert run['cpu_smoke'] is True and run['cpu_watchdog'] == run['watchdog_seconds'] == 7200
assert run['release_sha256'] == seal['release_sha256'] and run['input_sha256'] == sha(kit/'public_test/public_test.jsonl')
runtime = load_runtime(kit,'public_test')
details = []
for index,(row,trace) in enumerate(zip(rows,traces,strict=True)):
    assert set(row) == {'id','tool_calls','state_hash','time'}
    assert type(row['time']) is int and row['time'] == int(trace['elapsed_seconds']*1000)
    assert 0 <= trace['elapsed_seconds'] < 7200 and trace['watchdog_seconds'] == 7200
    assert not trace['execution_error'] and not trace['timed_out']
    assert trace['actual_calls_complete'] and trace['state_hash_known'] and trace['environment_owner'] == 'parent'
    content = {k:row[k] for k in ('id','tool_calls','state_hash')}
    for name in ('outcome.json','environment.json'):
        record = load(root/'cpu3/submission.watchdog'/f'{index:06d}'/name)
        assert record['prediction'] == content
        if name == 'environment.json':
            assert not record['pending']
    events = [e for e in trace['trace'] if isinstance(e.get('executed'),dict)]
    assert [e['executed'] for e in events] == row['tool_calls']
    env = runtime.ToolEnv('public_test',row['id'],root=kit)
    for call,event in zip(row['tool_calls'],events,strict=True):
        assert env.call(call['name'],call['arguments']) == event['result']
    assert env.get_state_hash() == row['state_hash']
    details.append({'row':index+1,'actual_calls_reexecuted':len(events),'state_hash_identical':True,'observations_identical':True})
container = load(root/'cpu3-container-inspect.json')
assert container['Image'] == image['Id'] and container['HostConfig']['NetworkMode'] == 'none'
assert container['State']['ExitCode'] == 0 and not container['State']['OOMKilled']
assert any(m['Destination'] == '/data' and m['Type'] == 'bind' and not m['RW'] for m in container['Mounts'])
vm = load(root/'cpu3-vm-memory-adjustment.json')
assert vm['status'] == 'RESTORED' and vm['restored_at'] and vm['last_action'] == 'restore'
settings = load(Path.home()/'Library/Group Containers/group.com.docker/settings-store.json')
assert all(settings.get(key) == value for key,value in vm['old'].items())
memory = int(subprocess.check_output(['docker','info','--format','{{json .MemTotal}}'],text=True))/2**20
assert abs(memory-vm['old']['MemoryMiB']) < 1024
log = root/'checker-cpu3-kit.log'
assert not log.exists()
check = subprocess.run([sys.executable,'-m','zaic_tools','--split','public_test','--root',str(kit),'--validate',str(root/'cpu3/submission.jsonl')],cwd=kit/'public_test',capture_output=True,text=True,timeout=120,check=False)
with log.open('x') as stream:
    stream.write(check.stdout+check.stderr)
assert check.returncode == 0
report = {'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'verdict':'GO','status':'PASS_CPU3_AND_VM_RESTORATION',
          'scope':'Raw exact-image offline CPU3 outputs independently replayed with ToolEnv. CPU7200s is not evidence of production30s or RTX5090 timing; archive/C4 remains separate.',
          'image_id':image['Id'],'source_commit':seal['source_commit'],'release_sha256':seal['release_sha256'],
          'real_ToolEnv_reexecuted_samples':len(details),'actual_calls_reexecuted':sum(r['actual_calls_reexecuted'] for r in details),'details':details,
          'kit_exit_code':check.returncode,'kit_log_sha256':sha(log),
          'vm_restoration':'RESTORED','independent_live_memory_mib':memory,
          'container_inspect_sha256':sha(root/'cpu3-container-inspect.json'),
          'network':'none','input_readonly':True,'separate_checker':True,'model_loaded':False,'archive_approved':False}
with target.open('x') as stream:
    json.dump(report,stream,indent=2)
    stream.write('\n')
print(json.dumps(report))
