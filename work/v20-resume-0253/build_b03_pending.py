import ast
import base64
import hashlib
import json
import lzma
from pathlib import Path

code = Path('.worktrees/train')
def sha(data):
    return hashlib.sha256(data).hexdigest()

for arm, cap in [('b', 4860)]:
    old = 'v20-g0-' + arm + '-02'
    jobid = 'v20-g0-' + arm + '-03'
    job = Path('kaggle/jobs') / jobid
    job.mkdir(parents=True, exist_ok=False)
    (job / 'kernel').mkdir()
    plan = json.loads((Path('kaggle/jobs') / old / 'plan.local.json').read_text())
    original_pins = dict(plan['pins'])
    plan['job'] = jobid
    plan['hard_wall_seconds'] = cap
    key = 'scripts/v20_g0_cuda.py'
    source = (code / key).read_bytes()
    compile(source, key, 'exec')
    plan['files'][key] = base64.b64encode(source).decode()
    plan['pins'][key] = sha(source)
    cfg = json.loads(base64.b64decode(plan['files']['bundle/config.json']))
    cfg['job'] = jobid
    config = json.dumps(cfg).encode()
    plan['files']['bundle/config.json'] = base64.b64encode(config).decode()
    plan['pins']['bundle/config.json'] = sha(config)
    changed = sorted(k for k, v in plan['pins'].items() if v != original_pins[k])
    assert changed == ['bundle/config.json', key]
    for name, encoded in plan['files'].items():
        assert sha(base64.b64decode(encoded)) == plan['pins'][name]
    tree = ast.parse(source)
    call = next(n for n in ast.walk(tree) if isinstance(n, ast.keyword) and n.arg == 'logits_to_keep')
    assert isinstance(call.value, ast.Name) and call.value.id == 'positions'
    worker = (code / 'scripts/v20_g0_worker.py').read_text()
    payload = base64.b64encode(lzma.compress(json.dumps({'worker': worker, 'plan': plan}).encode(), preset=9)).decode()
    outer = f"""import os,sys,subprocess,signal,json,time,base64,lzma
from pathlib import Path
started=time.monotonic();payload=json.loads(lzma.decompress(base64.b64decode({payload!r})))
p=Path('/kaggle/temp/v20_g0_worker.py');p.parent.mkdir(parents=True,exist_ok=True);p.write_text(payload['worker'])
plan=Path('/kaggle/temp/g0-plan.json');plan.write_text(json.dumps(payload['plan']))
process=subprocess.Popen([sys.executable,str(p),'--plan',str(plan)],start_new_session=True)
try:code=process.wait(timeout={cap-40})
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':{cap},'complete':code==0}}))
if code:raise RuntimeError('G0 incomplete; preserve checkpoints and measured outcomes')
"""
    compile(outer, jobid, 'exec')
    nb = {'cells': [{'cell_type': 'code', 'execution_count': None, 'metadata': {}, 'outputs': [], 'source': outer.splitlines(True)}], 'metadata': {'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'}}, 'nbformat': 4, 'nbformat_minor': 4}
    notebook = job / 'kernel/notebook.ipynb'
    notebook.write_text(json.dumps(nb, indent=2) + '\n')
    assert notebook.stat().st_size < 1000000
    meta = {'id': '<KAGGLE_OWNER>/zaic26-' + jobid, 'title': 'ZAIC26 ' + jobid, 'code_file': 'notebook.ipynb', 'language': 'python', 'kernel_type': 'notebook', 'is_private': True, 'enable_gpu': True, 'enable_internet': True, 'dataset_sources': [], 'competition_sources': [], 'kernel_sources': []}
    (job / 'kernel/kernel-metadata.json').write_text(json.dumps(meta, indent=2) + '\n')
    previous = json.loads((Path('outputs/kaggle') / old / 'collected/collection.json').read_text())
    previous['gpu_hours_actual'] += json.loads(Path('outputs/kaggle/v20-g0-b-01/collected/collection.json').read_text())['gpu_hours_actual']
    total = previous['gpu_hours_actual'] + cap / 3600
    assert total <= 1.5
    receipt = {'job': jobid, 'retry_of': old, 'retry_number': 2, 'authorization': 'PENDING explicit user exception to exhausted G0-B retry; preparation only', 'variant': 'G0-' + arm.upper(), 'estimate_hours': cap / 3600, 'hard_wall_seconds': cap, 'aggregate_gpu_cap': 1.5, 'prior_gpu_hours_actual': previous['gpu_hours_actual'], 'aggregate_reserved_hours': total, 'changed_payloads': changed, 'same_training_and_evaluation_data': True, 'cpu_index_source_check': True, 'cuda_execution_pending': True, 'evaluation_labels_uploaded': False, 'final_states_uploaded': False, 'heldout_overlap': 0, 'notebook_sha256': sha(notebook.read_bytes()), 'notebook_bytes': notebook.stat().st_size, 'files_sha256': plan['pins']}
    (job / 'plan.local.json').write_text(json.dumps(plan))
    (job / 'preflight.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({k: v for k, v in receipt.items() if k != 'files_sha256'}))
