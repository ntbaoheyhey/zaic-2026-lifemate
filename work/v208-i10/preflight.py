import base64,hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from unittest.mock import patch
ConcretePath=type(Path())
job=Path('kaggle/jobs/v20-i10-merge-cache-b-01')
pre=json.loads((job/'preflight.json').read_text());raw=(job/'plan.local.json').read_bytes();plan=json.loads(raw)
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(raw)==pre['plan_sha256']
files={k:base64.b64decode(v) for k,v in plan['files'].items()}
assert all(sha(v)==plan['pins'][k] for k,v in files.items())
config=json.loads(files['bundle/config.json']);ids=config['probe_ids']
rows=[json.loads(x) for x in files['bundle/evaluation/data/train/train.jsonl'].splitlines()]
assert len(rows)==20 and [r['id'] for r in rows]==ids
assert all(set(r)<={'id','context','history','audio_text'} for r in rows)
assert not any(name.endswith('messages.jsonl') for name in files)
states=[name for name in files if '/train_environment/' in name]
assert len(states)==20 and {n.split('/')[5] for n in states}==set(ids)
for name,data in files.items():
 assert not Path(name).is_absolute() and '..' not in Path(name).parts
 if name.endswith('.py'):compile(data,name,'exec')
code=''.join(json.loads((job/'kernel/notebook.ipynb').read_text())['cells'][0]['source'])
assert sha((job/'kernel/notebook.ipynb').read_bytes())==pre['notebook_sha256']
assert (job/'kernel/notebook.ipynb').stat().st_size<2_000_000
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
   assert 1759<=timeout<=1760
   return 0
 with patch('pathlib.Path',mapped),patch('subprocess.Popen',Process):exec(compile(code,'exact-notebook','exec'),{})
 assert len(calls)==1
 assert json.loads((root/'working/wall-result.json').read_text())['hard_budget_seconds']==1800
 stage=root/'stage';stage.mkdir()
 for name,data in files.items():
  p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 command=[sys.executable,'-c','import sys;sys.path[:0]='+repr([str(stage/'scripts'),str(stage/'src')])+';import v208_merge_worker,v208_cache_probe']
 result=subprocess.run(command,cwd=root,capture_output=True,text=True)
 assert result.returncode==0,result.stderr
report={'passed':True,'job':job.name,'pins':len(files),'sources':20,'train_only':True,'exact_bootstrap_deadline_seconds':1760,
 'actual_notebook_executed_with_fake_process':True,'sealed_source_imports':True,'inference_inputs_visible_only':True,'notebook_sha256':pre['notebook_sha256'],'CUDA_measured':False}
(job/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
