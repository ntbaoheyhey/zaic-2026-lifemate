import base64
import copy
import gzip
import hashlib
import json
import lzma
from pathlib import Path

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write_job(jobid, outer, meta, plan, pre):
    job = Path('kaggle/jobs') / jobid
    (job / 'kernel').mkdir(parents=True, exist_ok=False)
    compile(outer, jobid, 'exec')
    nb = {'cells': [{'cell_type': 'code', 'execution_count': None, 'metadata': {}, 'outputs': [], 'source': outer.splitlines(True)}], 'metadata': {'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'}}, 'nbformat': 4, 'nbformat_minor': 4}
    notebook = job / 'kernel/notebook.ipynb'
    notebook.write_text(json.dumps(nb, indent=2) + '\n')
    assert notebook.stat().st_size < 1000000
    meta.update(id='<KAGGLE_OWNER>/zaic26-' + jobid, title='ZAIC26 ' + jobid)
    (job / 'kernel/kernel-metadata.json').write_text(json.dumps(meta, indent=2) + '\n')
    pre.update(job=jobid, notebook_sha256=sha(notebook.read_bytes()), notebook_bytes=notebook.stat().st_size)
    (job / 'preflight.json').write_text(json.dumps(pre, indent=2) + '\n')
    (job / 'plan.local.json').write_text(json.dumps(plan))
    print(json.dumps({k: v for k, v in pre.items() if k not in ['files_sha256', 'file_pins']}))

load = lambda p: json.loads(Path(p).read_text())
old = Path('kaggle/jobs/v20-g0-r-02')
jobid = 'v20-g0-r-03'
cap = 4860
plan = load(old / 'plan.local.json')
plan.update(job=jobid, hard_wall_seconds=cap)
worker = Path('scripts/v20_g0_r_worker.py').read_text()
assert worker == Path('.worktrees/train/scripts/v20_g0_r_worker.py').read_text()
assert 'def evaluation_metadata(' in worker
compile(worker, 'worker', 'exec')
payload = base64.b64encode(gzip.compress(json.dumps({'worker': worker, 'plan': plan}).encode(), mtime=0)).decode()
outer = f'''import os,sys,subprocess,signal,json,time,base64,gzip
from pathlib import Path
started=time.monotonic();payload=json.loads(gzip.decompress(base64.b64decode({payload!r})))
p=Path('/kaggle/temp/v20_g0_r_worker.py');p.parent.mkdir(parents=True,exist_ok=True);p.write_text(payload['worker'])
plan=Path('/kaggle/temp/g0-r-plan.json');plan.write_text(json.dumps(payload['plan']))
process=subprocess.Popen([sys.executable,str(p),'--plan',str(plan)],start_new_session=True)
try:code=process.wait(timeout={cap-40})
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':{cap},'complete':code==0}}))
if code:raise RuntimeError('G0-R incomplete; retain completed measurements')
'''
meta = load(old / 'kernel/kernel-metadata.json')
pre = load(old / 'preflight.json')
prior = sum(load('outputs/kaggle/v20-g0-r-'+arm+'/collected/collection.json')['gpu_hours_actual'] for arm in ['01','02'])
pre.update(retry_of='v20-g0-r-02', retry_number=2, estimate_hours=cap/3600, hard_wall_seconds=cap, prior_gpu_hours_actual=prior, aggregate_reserved_hours=prior+cap/3600, aggregate_gpu_cap=1.5, source_commit='c12a76e', state='prepared', unchanged_evaluation_panels=True, explicit_flat_input=True, authorization='DECIDED v20.5: third diagnosed attempt; committed metadata repair, same original final R2, A152/H50 and alphas')
assert pre['aggregate_reserved_hours'] <= 1.5
assert plan['files'] == load(old / 'plan.local.json')['files']
assert plan['gold_files'] == load(old / 'plan.local.json')['gold_files']
for files,pins in [('files','file_pins'),('gold_files','gold_pins')]:
 for name,encoded in plan[files].items():
  assert sha(base64.b64decode(encoded))==plan[pins][name],name
pre['worker_sha256'] = sha(worker.encode())
write_job(jobid, outer, meta, plan, pre)
