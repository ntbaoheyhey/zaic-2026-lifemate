import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from unittest.mock import patch

ConcretePath = type(Path())
job = Path('kaggle/jobs/v20-g1-b02-i10-eval-03')
pre = json.loads((job/'preflight.json').read_text())
raw = (job/'plan.local.json').read_bytes()
plan = json.loads(raw)
sha = lambda b: hashlib.sha256(b).hexdigest()
assert sha(raw) == pre['plan_sha256']
assert zlib.decompress((job/'input/eval-plan.zlib').read_bytes()) == raw
files = {k:base64.b64decode(v,validate=True) for k,v in plan['files'].items()}
assert set(files)==set(plan['pins'])
assert all(sha(v)==plan['pins'][k] for k,v in files.items())
spec=json.loads(files['spec.json'])
assert spec['controller']['fewshot_token_budget']==0
assert spec['alpha']==1.0 and spec['inference_transform']=='untied-merge-cache-i10'
assert not any('public_test' in n or n.endswith(('messages.jsonl','training.jsonl')) for n in files)
for name,data in files.items():
 assert not Path(name).is_absolute() and '..' not in Path(name).parts
 if name.endswith('.py'): compile(data,name,'exec')
 if name.startswith(('scripts/','src/')):assert data==Path(name).read_bytes(),name
 if name.endswith('/train.jsonl'):
  rows=[json.loads(line) for line in data.splitlines()]
  assert all(set(row)<= {'id','context','history','audio_text','audio_path','audio'} for row in rows),name
nb=(job/'kernel/notebook.ipynb').read_bytes()
worker=(job/'input/eval-worker.py').read_bytes()
assert sha(nb)==pre['notebook_sha256'] and len(nb)<1_000_000
assert sha(worker)==pre['worker_sha256']
assert worker==Path('scripts/v208_g1_eval_worker.py').read_bytes()
code=''.join(json.loads(nb)['cells'][0]['source'])
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp)
 (root/'working').mkdir();(root/'input').mkdir()
 (root/'input/eval-plan.zlib').write_bytes((job/'input/eval-plan.zlib').read_bytes())
 (root/'input/eval-worker.py').write_bytes(worker)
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
   assert 10759<=timeout<=10760
   return 0
 with patch('pathlib.Path',mapped),patch('subprocess.Popen',Process):
  exec(compile(code,'exact-g1-notebook','exec'),{})
 assert len(calls)==1
 assert json.loads((root/'working/wall-result.json').read_text())['hard_budget_seconds']==10800
 stage=root/'stage';stage.mkdir()
 for name,data in files.items():
  p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 cmd=[sys.executable,'-c','import sys,json;from pathlib import Path;sys.path[:0]='+repr([str(stage/'scripts'),str(stage/'src')])+';from v20_g1_evaluate import evaluation_rows,runtime_config;root=Path('+repr(str(stage))+');spec=json.loads((root/"spec.json").read_text());runtime_config(spec["controller"]);assert len(evaluation_rows(root/"g1-evaluation","gold",spec)[0])==150;assert len(evaluation_rows(root/"g1-evaluation","audio",spec)[0])==152']
 result=subprocess.run(cmd,cwd=root,capture_output=True,text=True)
 assert result.returncode==0,result.stderr
report={'passed':True,'job':job.name,'pins':len(files),'panels':{'H150':150,'A152':152},'training':False,'labels_or_final_states_uploaded':False,'exact_bootstrap_deadline_seconds':10760,'sealed_source_imports':True,'no_demo_controller_preserved':True,'original_parent_receipts_pinned':True,'notebook_sha256':pre['notebook_sha256']}
(job/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
