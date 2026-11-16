import ast
import base64
import hashlib
import json
import lzma
import sys
from pathlib import Path

sys.path[:0] = ['.worktrees/train/scripts', '.worktrees/train/src']
from v20_teacher import rewrite_request
from v20_wording import intent_locked_request, load_requests

jobid = 'v20-g2-wording-intent-01'
root = Path('outputs/handoff/v20/g2-wording-intent-01')
assert not root.exists()
tasks = json.loads(Path('outputs/handoff/v20/g2-manifest-01/tasks.json').read_text())
old = json.loads(Path('outputs/handoff/v20/g2-teacher-pilot-01/reference.local.json').read_text())
excluded = {t['id'] for t in old}
requests = {t['visible_input']['request'] for t in old}
previous = [r for f in ('g2-wording-01','g2-wording-scale-01') for r in json.loads((Path('outputs/handoff/v20')/f/'requests.json').read_text())]
excluded.update(r['id'] for r in previous)
requests.update(r['request'] for r in previous)
selected = []
for panel in ('train', 'public'):
    ranked = sorted((t for t in tasks if t['runtime_panel'] == panel and t['id'] not in excluded), key=lambda t: hashlib.sha256(('v20-wording-intent-01:' + t['id']).encode()).hexdigest())
    count = 0
    for task in ranked:
        if task['visible_input']['request'] in requests:
            continue
        selected.append(task)
        requests.add(task['visible_input']['request'])
        count += 1
        if count == 25:
            break
    assert count == 25
root.mkdir()
rows = [intent_locked_request({k: rewrite_request(t)[k] for k in ('id', 'request', 'locked_values')}) for t in selected]
request_path = root / 'requests.json'
request_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n')
assert len(load_requests(request_path)) == 50
assert not ({r['id'] for r in rows} & excluded)
config = json.loads(Path('work/v20/teacher-readiness.json').read_text())
config.update(planned_gpu_hours=0.75, budget_parent='G2-c batch1 cap4h; previous batch components actual2.114581389h', gpu_verified=True)
(root / 'teacher.json').write_text(json.dumps(config, indent=2) + '\n')
files = {'bundle/requests.json': request_path.read_bytes(), 'bundle/teacher.json': (root / 'teacher.json').read_bytes()}
pending = ['v20_wording']; seen = set()
while pending:
    name = pending.pop(); p = Path('.worktrees/train/scripts') / (name + '.py')
    if name in seen or not p.exists():
        continue
    seen.add(name); files['scripts/' + name + '.py'] = p.read_bytes()
    for node in ast.walk(ast.parse(p.read_text())):
        if isinstance(node, ast.ImportFrom) and node.module:
            pending.append(node.module.split('.')[0])
        elif isinstance(node, ast.Import):
            pending.extend(x.name.split('.')[0] for x in node.names)
sha = lambda value: hashlib.sha256(value).hexdigest()
plan = {'job': jobid, 'model': config, 'files': {k: base64.b64encode(v).decode() for k, v in files.items()}, 'pins': {k: sha(v) for k, v in files.items()}}
worker = '''import base64,hashlib,json,os,subprocess,sys
from pathlib import Path
p=json.loads(Path(sys.argv[1]).read_text());stage=Path('/kaggle/temp')/p['job'];stage.mkdir(exist_ok=False);out=Path('/kaggle/working')
for name,value in p['files'].items():
 b=base64.b64decode(value);assert hashlib.sha256(b).hexdigest()==p['pins'][name]
 target=stage/name;assert target.resolve().is_relative_to(stage);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b)
with (out/'install.log').open('x') as log:
 subprocess.run([sys.executable,'-m','pip','uninstall','-y','torchao'],check=True,stdout=log,stderr=subprocess.STDOUT,timeout=90)
 subprocess.run([sys.executable,'-m','pip','install','--only-binary=:all:','vllm=='+p['model']['vllm_version']],check=True,stdout=log,stderr=subprocess.STDOUT,timeout=720)
from huggingface_hub import snapshot_download
base=stage/'model';snapshot_download(p['model']['repo_id'],revision=p['model']['revision'],local_dir=base,allow_patterns=['*.json','*.safetensors','*.jinja','*.txt'])
(out/'input-provenance.json').write_text(json.dumps({'pins':p['pins'],'model':p['model'],'slots':50,'evaluation_labels_uploaded':False,'reference_hashes_uploaded':False,'synthetic_request_only':True}))
env=dict(os.environ,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONPATH=str(stage/'scripts'),VLLM_WORKER_MULTIPROC_METHOD='spawn')
subprocess.run([sys.executable,str(stage/'scripts/v20_wording.py'),'run','--requests',str(stage/'bundle/requests.json'),'--config',str(stage/'bundle/teacher.json'),'--model',str(base),'--output',str(out/'pilot')],env=env,check=True)
'''
compile(worker, 'worker', 'exec')
payload = base64.b64encode(lzma.compress(json.dumps({'plan': plan, 'worker': worker}).encode())).decode()
outer = f'''import base64,json,lzma,os,signal,subprocess,sys,time
from pathlib import Path
start=time.monotonic();p=json.loads(lzma.decompress(base64.b64decode({payload!r})))
worker=Path('/kaggle/temp/v20_wording_worker.py');worker.parent.mkdir(parents=True,exist_ok=True);worker.write_text(p['worker'])
plan=Path('/kaggle/temp/v20_wording_plan.json');plan.write_text(json.dumps(p['plan']))
process=subprocess.Popen([sys.executable,str(worker),str(plan)],start_new_session=True)
try:code=process.wait(timeout=2640)
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'seconds':time.monotonic()-start,'hard_budget_seconds':2700,'complete':code==0}}))
if code:raise RuntimeError('Wording pilot incomplete; preserve completed microbatches')
'''
compile(outer, 'notebook', 'exec')
job = Path('kaggle/jobs') / jobid
(job / 'kernel').mkdir(parents=True, exist_ok=False)
nb = {'cells': [{'cell_type': 'code', 'execution_count': None, 'metadata': {}, 'outputs': [], 'source': outer.splitlines(True)}], 'metadata': {'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'}}, 'nbformat': 4, 'nbformat_minor': 4}
(job / 'kernel/notebook.ipynb').write_text(json.dumps(nb, indent=2) + '\n')
(job / 'kernel/kernel-metadata.json').write_text(json.dumps({'id': '<KAGGLE_OWNER>/zaic26-' + jobid, 'title': 'ZAIC26 ' + jobid, 'code_file': 'notebook.ipynb', 'language': 'python', 'kernel_type': 'notebook', 'is_private': True, 'enable_gpu': True, 'enable_internet': True, 'dataset_sources': [], 'kernel_sources': [], 'competition_sources': []}, indent=2) + '\n')
receipt = {'job': jobid, 'variant': 'G2-wording-intent-01', 'estimate_hours': 0.75, 'hard_wall_seconds': 2700, 'slots': 50, 'train_app_slots': 25, 'unseen_app_slots': 25, 'overlap_previous_pilot_ids': 0, 'overlap_previous_requests': 0, 'source': 'existing verified G2 manifest; frozen family exclusions preserved', 'evaluation_labels_uploaded': False, 'final_states_uploaded': False, 'reference_hashes_uploaded': False, 'notebook_sha256': sha((job / 'kernel/notebook.ipynb').read_bytes()), 'notebook_bytes': (job / 'kernel/notebook.ipynb').stat().st_size, 'files_sha256': plan['pins'], 'parent_gpu_hours_prior': 2.1145813888888885, 'aggregate_reserved': 2.8645813888888885, 'gate': 'exact locks plus original hash-selected manual18/20; semantic review is candidate filter', 'recipe': 'complete-request-v2-intent-locks', 'status': 'prepared'}
for p in (root / 'preflight.json', job / 'preflight.json'):
    p.write_text(json.dumps(receipt, indent=2) + '\n')
assert receipt['notebook_bytes'] < 1000000
print(json.dumps({k: v for k, v in receipt.items() if k != 'files_sha256'}))
