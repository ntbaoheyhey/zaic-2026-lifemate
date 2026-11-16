import datetime
import fcntl
import hashlib
import json
import shutil
from pathlib import Path

bus = Path('outputs/handoff/v22')
job = 'v22b-release-cuda20-02'
out = Path('outputs/kaggle') / job / 'collected'
receipt = json.loads((out / 'collection.json').read_text())
plan = json.loads((Path('.worktrees/ship/kaggle/jobs') / job / 'plan.local.json').read_text())
ids = [json.loads(line)['id'] for line in (out / 'reference.jsonl').read_text().splitlines()]
assert hashlib.sha256('\n'.join(ids).encode()).hexdigest() == plan['ids_sha256']
assert receipt['status'] == 'PASS' and receipt['exact'] == 19 and receipt['timeout_prefixes'] == 1
now = datetime.datetime.now().astimezone().isoformat()

def save(path, value):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, indent=2) + '\n')
    temp.replace(path)

record = dict(session='B', time=receipt['time'], model='C2-c1178 + ASR2',
    recipe='B6 offline package vs generic sample-batched I10 evaluation', epoch=0,
    metric='public20_parity', value=True, clips=20, job=job, exact=19,
    allowed_timeout_prefixes=1, non_timeout_differences=0,
    physical_gpu_hours=receipt['physical_gpu_hours_actual'], release_sha256=receipt['release_sha256'])
f = (bus / 'RESULTS.jsonl').open('a+')
fcntl.flock(f, fcntl.LOCK_EX)
f.seek(0)
existing = [json.loads(line) for line in f if line.strip()]
assert not any(x.get('job') == job and x.get('metric') == 'public20_parity' for x in existing)
f.seek(0, 2)
f.write(json.dumps(record) + chr(10))
f.flush()
fcntl.flock(f, fcntl.LOCK_UN)
f.close()
done = dict(step='B6', time=now, status='PASS', checkpoint='C2-c1178', asr='ASR2',
    public20_parity=record, source_plan_sha256=receipt['source_plan_sha256'],
    evidence=str(out / 'collection.json'), cpu_evidence='outputs/handoff/v22/B6-cpu.json',
    runtime_contract='30-second process watchdog;27-second internal budget;sample-batched ASR;durable output;offline socket guard',
    docker_image_built=False, container_network_none_smoke='B7 pending')
assert not (bus / 'B6.done').exists()
save(bus / 'B6.done', done)
b2a = json.loads((bus / 'B2A.json').read_text())
b2a['updated'] = now
b2a['release_parity'] = {**b2a['release_parity'], 'status':'PASS', 'exact':19,
    'timeout_prefixes':1, 'asr_batching_difference':0,
    'release_sha256':receipt['release_sha256'], 'collected_evidence':str(out / 'collection.json'),
    'docker_build':'B7 scheduled for 14 November 20:00 VN'}
save(bus / 'B2A.json', b2a)
lines = (bus / 'B-NOW.md').read_text().splitlines()
lines[0] = 'Step: B2 ASR screen running; B6 DONE: collected CUDA20 PASS 19 exact + 1 timeout prefix.'
lines[1] = 'Running: acc17 W-PM/W-T ETA09:16; acc18 W-PL/W-L3 retry2 ETA10:12; Q-X upload PID54094 active before GPU claim.'
lines[2] = 'Next: monitor ASR smoke/epochs and Q-X upload; collect finished screen without weights; B3 follows selected B2 receipt.'
lines[5] = 'SOLUTION: B6.done; 0 non-timeout differences, 0.3634 physical GPU-h; full Docker build starts14Nov20:00 per B7.'
lines[-1] = 'Updated: ' + now
(bus / 'B-NOW.md').write_text('\n'.join(lines) + '\n')
print(json.dumps({'B6':'DONE', 'exact':19, 'timeout_prefixes':1,
    'physical_gpu_hours':receipt['physical_gpu_hours_actual'],
    'disk_free_gib':shutil.disk_usage('.').free / 2**30}))
