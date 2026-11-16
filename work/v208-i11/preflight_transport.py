import base64,hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from unittest.mock import patch
ConcretePath=type(Path());job=Path('work/v208-i11/repaired/v20-i11-liger-b-01')
pre=json.loads((job/'preflight.json').read_text());raw=(job/'plan.local.json').read_bytes();plan=json.loads(raw);sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(raw)==pre['plan_sha256']
files={k:base64.b64decode(v) for k,v in plan['files'].items()}
assert all(sha(v)==plan['pins'][k] for k,v in files.items())
config=json.loads(files['bundle/config.json']);messages=[json.loads(x) for x in files['bundle/messages.jsonl'].splitlines()]
assert len(messages)==100 and {r['id'] for r in messages}==set(config['source_ids'])
assert not set(config['source_ids']) & set(config['excluded_ancestry'])
assert config['backward_only'] and config['optimizer_updates']==0
assert not any(name.startswith('bundle/evaluation/') for name in files)
assert not any(name.startswith('vendor/') for name in files)
assert not any('public_test' in name for name in files)
for name,data in files.items():
 assert not Path(name).is_absolute() and '..' not in Path(name).parts
 if name.endswith('.py'):compile(data,name,'exec')
code=''.join(json.loads((job/'kernel/notebook.ipynb').read_text())['cells'][0]['source'])
assert sha((job/'kernel/notebook.ipynb').read_bytes())==pre['notebook_sha256']
assert (job/'kernel/notebook.ipynb').stat().st_size<1_000_000
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp);(root/'working').mkdir()
 def mapped(p):
  p=str(p)
  return root/p.removeprefix('/kaggle/') if p.startswith('/kaggle/') else ConcretePath(p)
 calls=[]
 class Process:
  def __init__(self,command,**kwargs):
   assert kwargs['start_new_session'];calls.append(command);self.pid=1
   assert ConcretePath(command[-1]).read_bytes()==raw
  def wait(self,timeout):
   assert 2659<=timeout<=2660
   return 0
 with patch('pathlib.Path',mapped),patch('subprocess.Popen',Process):exec(compile(code,'exact-notebook','exec'),{})
 assert len(calls)==1 and json.loads((root/'working/wall-result.json').read_text())['hard_budget_seconds']==2700
 stage=root/'stage';stage.mkdir()
 for name,data in files.items():
  p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 command=[sys.executable,'-c','import sys;sys.path[:0]='+repr([str(stage/'scripts'),str(stage/'src')])+';import v208_liger_probe,v20_g0_cuda']
 result=subprocess.run(command,cwd=root,capture_output=True,text=True)
 assert result.returncode==0,result.stderr
import importlib.util,io
spec=importlib.util.spec_from_file_location('sealed_probe_worker',job/'input/fit-worker.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
wheel=Path('work/v208-liger/liger_kernel-0.8.5-py3-none-any.whl').read_bytes()
with tempfile.TemporaryDirectory() as tmp:
 with patch('urllib.request.urlopen',return_value=io.BytesIO(wheel)) as network:
  fetched=module.liger_wheel(tmp)
  assert fetched.read_bytes()==wheel and network.call_count==1
  assert module.liger_wheel(tmp)==fetched and network.call_count==1
report={'passed':True,'job':job.name,'pins':len(files),'train_sources':100,'eval_inputs_uploaded':0,
 'exact_bootstrap_deadline_seconds':2660,'actual_notebook_executed_with_fake_process':True,'sealed_source_imports':True,
 'backward_only':True,'optimizer_updates':0,'train_targets_original_clean100':True,
 'notebook_sha256':pre['notebook_sha256'],'CUDA_measured':False,'exact_pinned_wheel_fetch_and_cache':True,'notebook_below_1MB':True}
(job/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
