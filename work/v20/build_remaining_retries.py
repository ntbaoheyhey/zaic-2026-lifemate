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
old = Path('kaggle/jobs/v20-g0-r-01')
jobid = 'v20-g0-r-02'
cap = 5220
plan = load(old / 'plan.local.json')
plan.update(job=jobid, hard_wall_seconds=cap, r2_flat_input=True)
worker = Path('scripts/v20_g0_r_worker.py').read_text()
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
meta['kernel_sources'] = [ref for ref in meta['kernel_sources'] if 'asr' in ref]
assert len(meta['kernel_sources']) == 1
transfer = load('work/v20/r2-input-transfer/receipt.local.json')
assert transfer['private'] and transfer['selected_final_only']
meta['dataset_sources'].append(transfer['ref'])
pre = load(old / 'preflight.json')
prior = load('outputs/kaggle/v20-g0-r-01/collected/collection.json')['gpu_hours_actual']
pre.update(retry_of='v20-g0-r-01', retry_number=1, estimate_hours=cap/3600, hard_wall_seconds=cap, prior_gpu_hours_actual=prior, aggregate_reserved_hours=prior+cap/3600, aggregate_gpu_cap=1.5, source_commit='c806b8e', state='prepared', unchanged_evaluation_panels=True, explicit_flat_input=True)
assert pre['aggregate_reserved_hours'] <= 1.5
write_job(jobid, outer, meta, plan, pre)

old = Path('kaggle/jobs/v20-g2-teacher-pilot-01')
jobid = 'v20-g2-teacher-pilot-02'
cap = 1728
notebook = load(old / 'kernel/notebook.ipynb')
outer = ''.join(notebook['cells'][0]['source'])
import ast
tree = ast.parse(outer)
encoded = next(n.args[0].value for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == 'b64decode')
payload = json.loads(lzma.decompress(base64.b64decode(encoded)))
original_pins = copy.deepcopy(payload['plan']['pins'])
payload['plan']['job'] = jobid
assert payload['plan']['pins'] == original_pins
replacement = base64.b64encode(lzma.compress(json.dumps(payload).encode())).decode()
outer = outer.replace(repr(encoded), repr(replacement))
assert "worker.write_text(p['worker'])" in outer
outer = outer.replace("worker.write_text(p['worker'])", "worker.parent.mkdir(parents=True,exist_ok=True);worker.write_text(p['worker'])")
outer = outer.replace('timeout=1760', 'timeout=' + str(cap-40)).replace("'hard_budget_seconds':1800", "'hard_budget_seconds':" + str(cap))
pre = load(old / 'preflight.json')
prior = load('outputs/kaggle/v20-g2-teacher-pilot-01/collected/collection.json')['gpu_hours_actual']
pre.update(retry_of='v20-g2-teacher-pilot-01', retry_number=1, estimate_hours=cap/3600, hard_wall_seconds=cap, prior_gpu_hours_actual=prior, aggregate_reserved_hours=prior+cap/3600, aggregate_gpu_cap=.5, same_tasks_model_and_worker=True, fix='Create Kaggle temporary directory before writing worker')
assert pre['aggregate_reserved_hours'] <= .5
write_job(jobid, outer, load(old / 'kernel/kernel-metadata.json'), payload['plan'], pre)
