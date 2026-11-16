import base64,hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from unittest.mock import patch
ConcretePath=type(Path());job=Path('kaggle/jobs/v20-f1-i10-eval-01')
pre=json.loads((job/'preflight.json').read_text());raw=(job/'plan.local.json').read_bytes();plan=json.loads(raw);sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(raw)==pre['plan_sha256']
files={k:base64.b64decode(v) for k,v in plan['files'].items()}
assert all(sha(v)==plan['pins'][k] for k,v in files.items())
config=json.loads(files['bundle/config.json']);messages=[json.loads(x) for x in files['bundle/messages.jsonl'].splitlines()]
assert len(messages)==100 and {r['id'] for r in messages}==set(config['source_ids'])
assert not set(config['source_ids']) & set(config['excluded_ancestry'])
evalconfig=json.loads(files['bundle/evaluation/config.json']);assert len(evalconfig['panels']['train100'])==100 and len(evalconfig['panels']['h50'])==50
assert not set(evalconfig['panels']['train100']) & set(evalconfig['panels']['h50'])
assert set(evalconfig['panels']['train100'])==set(config['source_ids'])
visible=[json.loads(x) for x in files['bundle/evaluation/data/train/train.jsonl'].splitlines()]
assert all(set(r)<={'id','context','history','audio_text','audio'} for r in visible)
assert not any('public_test' in name for name in files)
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
   assert 8959<=timeout<=8960
   return 0
 with patch('pathlib.Path',mapped),patch('subprocess.Popen',Process):exec(compile(code,'exact-notebook','exec'),{})
 assert len(calls)==1 and json.loads((root/'working/wall-result.json').read_text())['hard_budget_seconds']==9000
 stage=root/'stage';stage.mkdir()
 for name,data in files.items():
  p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 command=[sys.executable,'-c','import sys;sys.path[:0]='+repr([str(stage/'scripts'),str(stage/'src')])+';import v208_fit_recheck,v208_cache_probe,v20_g0_cuda']
 result=subprocess.run(command,cwd=root,capture_output=True,text=True)
 assert result.returncode==0,result.stderr
report={'passed':True,'job':job.name,'pins':len(files),'teacher_sources':100,'teacher_targets_expected':501,'train100':100,'h50':50,
 'exact_bootstrap_deadline_seconds':8960,'actual_notebook_executed_with_fake_process':True,'sealed_source_imports':True,
 'heldout_visible_only':True,'train_targets_original_clean100':True,'notebook_sha256':pre['notebook_sha256'],'CUDA_measured':False}
(job/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
