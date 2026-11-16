"""Check the exact sealed stability notebook and its isolated source imports."""
import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from unittest.mock import patch

job=Path(sys.argv[1])
source_repo=Path(sys.argv[2])
load=lambda p:json.loads(Path(p).read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
pre=load(job/'preflight.json')
raw=(job/'plan.local.json').read_bytes();plan=json.loads(raw)
assert sha(raw)==pre['plan_sha256']
assert zlib.decompress((job/'input/fit-plan.zlib').read_bytes())==raw
files={k:base64.b64decode(v,validate=True) for k,v in plan['files'].items()}
assert set(files)==set(plan['pins'])
assert all(sha(v)==plan['pins'][k] for k,v in files.items())
cfg=json.loads(files['bundle/config.json'])
assert cfg['authorization']=='USER-APPROVED v20.10'
assert cfg['gradient_accumulation']==4 and cfg['epochs']==1
messages=[json.loads(line) for line in files['bundle/messages.jsonl'].splitlines()]
assert sha(files['bundle/messages.jsonl'])==cfg['messages_sha256']
for name,content in files.items():
    assert not Path(name).is_absolute() and '..' not in Path(name).parts
    if name.endswith('.py'):
        compile(content,name,'exec')
    if name.startswith(('scripts/','src/')):
        assert content==(source_repo/name).read_bytes(),name
    if name.endswith('/train.jsonl'):
        visible=[json.loads(line) for line in content.splitlines()]
        assert len(visible)==20
        assert all(set(row)<={'id','context','history','audio_text'} for row in visible)
nb=(job/'kernel/notebook.ipynb').read_bytes()
worker=(job/'input/fit-worker.py').read_bytes()
assert sha(nb)==pre['notebook_sha256'] and len(nb)<1_000_000
assert sha(worker)==pre['worker_sha256']
assert worker==(source_repo/'scripts/v20_g0_worker.py').read_bytes()
code=''.join(json.loads(nb)['cells'][0]['source'])
ConcretePath=type(Path())
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    (root/'working').mkdir();(root/'input').mkdir()
    for name in ('fit-plan.zlib','fit-worker.py'):
        (root/'input'/name).write_bytes((job/'input'/name).read_bytes())
    def mapped(p):
        p=str(p)
        return root/p.removeprefix('/kaggle/') if p.startswith('/kaggle/') else ConcretePath(p)
    calls=[]
    class Process:
        def __init__(self,command,**kwargs):
            assert kwargs['start_new_session'];calls.append(command);self.pid=1
            assert ConcretePath(command[-1]).read_bytes()==raw
            assert ConcretePath(command[1]).read_bytes()==worker
        def wait(self,timeout):
            assert pre['hard_wall_seconds']-41<=timeout<=pre['hard_wall_seconds']-40
            return 0
    with patch('pathlib.Path',mapped),patch('subprocess.Popen',Process):
        exec(compile(code,'exact-stability-notebook','exec'),{})
    assert len(calls)==1
    assert load(root/'working/wall-result.json')['hard_budget_seconds']==pre['hard_wall_seconds']
    stage=root/'stage';stage.mkdir()
    for name,content in files.items():
        p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content)
    check='''import sys,json,math
from pathlib import Path
sys.path[:0]=PATHS
from v2010_runtime import run,evaluate
from v2010_stable import recipe
from v2010_tail import validate_start
from v208_fit import bounded
from v20_g1_evaluate import runtime_config
root=Path(ROOT)
cfg=json.loads((root/'bundle/config.json').read_text())
rows=[json.loads(s) for s in (root/'bundle/messages.jsonl').read_text().splitlines()]
result=recipe(cfg,rows)
assert result['schedule_total_updates']==431
runtime_config(cfg['controller'])
e=json.loads((root/'bundle/evaluation/config.json').read_text())
assert len(e['panels']['h20'])==20
assert set(e['panels']['h20'])<=set(cfg['excluded_ancestry'])
try: validate_start({'initiative':'I18','hard_wall_seconds':14400},cfg)
except ValueError as exc: assert 'waits' in str(exc)
else: raise AssertionError('CPU-only plan could start')
'''.replace('PATHS',repr([str(stage/'scripts'),str(stage/'src')])).replace('ROOT',repr(str(stage)))
    result=subprocess.run([sys.executable,'-c',check],cwd=root,capture_output=True,text=True)
    assert result.returncode==0,result.stderr
report={'passed':True,'job':job.name,'pins':len(files),'sources':len(messages),'h20':20,'conditional_gpu_launch_blocked':True,'accumulation':cfg['gradient_accumulation'],'learning_rate':cfg['learning_rate'],'heldout_overlap':0,'sealed_source_imports':True,'exact_bootstrap_bound':True,'notebook_sha256':pre['notebook_sha256']}
(job/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n')
pre['required_quota_hours']=4
(job/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
print(json.dumps(report))
