from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import os, json, subprocess, shutil, signal

job = 'l10-train-bon12-01'
def now():
    return datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))

def atomic(path, data):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + '.tmp-L')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    temporary.replace(path)

assert shutil.disk_usage('.').free / 2**30 >= 120
assert not Path('outputs/l10-train-bon12-01.jsonl').exists()
assert not Path('outputs/l10-grammar-generate-01.json').exists()
lock = Path('outputs/handoff/mac-model.lockdir')
lock.mkdir()
owner = dict(session='L', job=job, started_at=now().isoformat(),
             deadline=(now() + timedelta(minutes=50)).isoformat(), status='running')
atomic(lock / 'owner.json', owner)
env = dict(os.environ, PYTHONPATH='src:scripts:outputs/l10-grammar-deps',
           HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')

def run(name, cmd, seconds):
    with Path('outputs/' + name + '.local.log').open('x') as logfile:
        process = subprocess.Popen(cmd, env=env, stdout=logfile,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        owner.update(pid=process.pid, command=cmd, phase=name)
        atomic('outputs/handoff/mac-model.json', owner)
        atomic('outputs/' + name + '.launch.local.json', owner)
        print(name, process.pid, flush=True)
        try:
            rc = process.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGINT)
            try:
                rc = process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGTERM)
                rc = process.wait(timeout=15)
        atomic('outputs/' + name + '.exit.local.json',
               dict(job=name, exit_code=rc, finished_at=now().isoformat()))
        return rc

try:
    code = run(job, ['../../.venv-full/bin/python', 'scripts/l10_train_bon.py',
                    '--job', job, '--output', 'outputs/l10-train-bon12-01.jsonl'], 2700)
    if code == 0:
        run('l10-grammar-generate-01',
            ['../../.venv-full/bin/python', 'scripts/l10_grammar_generate.py',
             '--job', job, '--output', 'outputs/l10-grammar-generate-01.json'], 300)
finally:
    if json.loads((lock / 'owner.json').read_text()).get('job') == job:
        (lock / 'owner.json').unlink()
        lock.rmdir()
