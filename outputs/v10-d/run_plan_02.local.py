"""One-shot local process supervisor; never a recurring schedule."""
import json, os, shutil, signal, subprocess, sys, time
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, 'src')
from lifemate.run_io import atomic_json
plan_path = Path(sys.argv[1])
plan = json.loads(plan_path.read_text())
job = plan['job']
status_path = Path('outputs/v10-d') / (job + '.status.json')
if status_path.exists():
    raise SystemExit('Refuse existing supervisor output')
if shutil.disk_usage('.').free / 2**30 < 120:
    raise SystemExit('Disk policy prevents new model job')
lock = Path('outputs/handoff/mac-model.lockdir')
lock.mkdir()
now = datetime.now().astimezone()
owner = dict(session='D', job=job, pid=os.getpid(), status='running',
             started_at=now.isoformat(), deadline=(now+timedelta(seconds=plan['max_seconds'])).isoformat())
atomic_json(lock/'owner.json', owner)
atomic_json('outputs/handoff/mac-model.json', owner)
status = dict(owner, plan=str(plan_path), stages=[])
atomic_json(status_path, status)
deadline = time.monotonic()+min(plan['max_seconds'], 6900)
child = None
try:
    for stage in plan['stages']:
        if shutil.disk_usage('.').free / 2**30 < 120:
            raise RuntimeError('Disk below120GiB; no next stage')
        remaining = deadline-time.monotonic()
        if remaining < stage.get('minimum_remaining_seconds', 0):
            status.update(status='budget_finished', next_stage=stage['id'])
            break
        if any(Path(p).exists() for p in stage.get('fresh_outputs', [])):
            raise RuntimeError('Refuse existing stage output: '+stage['id'])
        record = dict(id=stage['id'], status='running', command=stage['command'],
                      started_at=datetime.now().astimezone().isoformat())
        status['stages'].append(record)
        journal=Path('research/lifemate/experiments-d.jsonl')
        with journal.open('a') as jf:
            jf.write(json.dumps(dict(id=stage['id'], time=record['started_at'], session='D', supervisor=job, command=stage['command'], journal_policy='one row per stage; status in supervisor artifact'), ensure_ascii=False)+'\n')
        atomic_json(status_path, status)
        with Path(stage['log']).open('xb') as log:
            child = subprocess.Popen(stage['command'], stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            record['pid'] = child.pid
            atomic_json(status_path, status)
            try:
                code = child.wait(timeout=max(1,min(2700,remaining)))
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()
                raise RuntimeError('Local D supervisor deadline')
        record.update(status='complete' if code==0 else 'failed', exit_code=code,
                      completed_at=datetime.now().astimezone().isoformat())
        atomic_json(status_path, status)
        nowpath=Path('research/lifemate/D-NOW.md')
        lines=[line for line in nowpath.read_text().splitlines() if not line.startswith('- Job D supervisor:')]
        lines.append('- Job D supervisor: '+job+'; xong '+stage['id']+'='+record['status']+'; status '+str(status_path))
        temp=nowpath.with_suffix('.md.tmp')
        temp.write_text('\n'.join(lines)+'\n')
        temp.replace(nowpath)
        child = None
        if code:
            raise RuntimeError('Stage failed: '+stage['id'])
    else:
        status['status']='complete'
except BaseException as error:
    status.update(status='failed', error=repr(error))
    if child is not None and child.poll() is None:
        os.killpg(child.pid, signal.SIGTERM)
        child.wait(timeout=10)
    raise
finally:
    status['completed_at']=datetime.now().astimezone().isoformat()
    atomic_json(status_path, status)
    current=json.loads(Path('outputs/handoff/mac-model.json').read_text())
    if current.get('session')=='D' and current.get('job')==job and current.get('pid')==os.getpid():
        atomic_json('outputs/handoff/mac-model.json', {**owner, 'status':status['status'], 'completed_at':status['completed_at']})
        (lock/'owner.json').unlink()
        lock.rmdir()
