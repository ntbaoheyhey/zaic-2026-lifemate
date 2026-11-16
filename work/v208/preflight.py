import ast,base64,hashlib,json,subprocess,sys,tempfile,zlib
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=['scripts','src']
from v208_fit import approved_recipe
ConcretePath=type(Path())
sha=lambda x:hashlib.sha256(x).hexdigest()
job=Path(sys.argv[1]);pre=json.loads((job/'preflight.json').read_text());plan=json.loads((job/'plan.local.json').read_text())
assert sha((job/'plan.local.json').read_bytes())==pre['plan_sha256']
files={k:base64.b64decode(v) for k,v in plan['files'].items()};assert all(sha(v)==plan['pins'][k] for k,v in files.items())
cfg=json.loads(files['bundle/config.json']);rows=[json.loads(x) for x in files['bundle/messages.jsonl'].splitlines()]
approved_recipe(cfg,rows)
assert len(rows)==(3267 if pre['arm']=='G1-B' else 100)
if pre['arm']=='G1-B':
 manifest=json.loads(files['g1-evaluation/manifest.json']);assert {k:len(v) for k,v in manifest['panels'].items()}=={'H150':150,'A152':152}
 for mode in ('gold','audio'):
  records=[json.loads(x) for x in files[f'g1-evaluation/{mode}.jsonl'].splitlines()]
  assert all(set(r)<={'id','context','history','audio_text' if mode=='gold' else 'audio'} for r in records)
 assert not any(n.startswith('bundle/evaluation/') for n in files)
for name,data in files.items():
 assert not Path(name).is_absolute() and '..' not in Path(name).parts
 if name.endswith('.py'):compile(data,name,'exec')
code=''.join(json.loads((job/'kernel/notebook.ipynb').read_text())['cells'][0]['source'])
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp);(root/'working').mkdir();inputdir=root/'input/datasets/owner/slug/versions/1';inputdir.mkdir(parents=True)
 (inputdir/'fit-plan.zlib').write_bytes((job/'input/fit-plan.zlib').read_bytes());(inputdir/'fit-worker.py').write_bytes((job/'input/fit-worker.py').read_bytes())
 def mapped(p):
  p=str(p)
  if p.startswith('/kaggle/'):return root/p.removeprefix('/kaggle/')
  return ConcretePath(p)
 calls=[]
 class Process:
  def __init__(self,command,**kwargs):
   assert kwargs['start_new_session'];calls.append(command);self.pid=1
   assert ConcretePath(command[-1]).read_bytes()==(job/'plan.local.json').read_bytes()
  def wait(self,timeout):
   assert pre['hard_wall_seconds']-41<=timeout<=pre['hard_wall_seconds']-40
   return 0
 with patch('pathlib.Path',mapped),patch('subprocess.Popen',Process):exec(compile(code,'actual-notebook','exec'),{})
 assert len(calls)==1
 assert json.loads((root/'working/wall-result.json').read_text())['hard_budget_seconds']==pre['hard_wall_seconds']
 stage=root/'stage';stage.mkdir()
 for n,data in files.items():
  p=stage/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 (stage/"scripts/v20_g0_worker.py").write_bytes((job/"input/fit-worker.py").read_bytes())
 # Import using only the actual sealed source, not a checkout fallback.
 command=[sys.executable,'-c',"import sys;sys.path[:0]="+repr([str(stage/'scripts'),str(stage/'src')])+";import v20_g0_worker,v20_g0_cuda,v208_fit"+(';import v20_g1_evaluate,v20_prepare_g1_eval_spec' if pre['arm']=='G1-B' else '')]
 p=subprocess.run(command,cwd=root,capture_output=True,text=True);assert p.returncode==0,p.stderr
report={'passed':True,'job':job.name,'pins':len(files),'sources':len(rows),'exact_bootstrap_deadline_seconds':pre['hard_wall_seconds']-40,'actual_notebook_executed_with_fake_process':True,'sealed_source_imports':True,'heldout_inputs_visible_only':True,'notebook_sha256':pre['notebook_sha256'],'CUDA_measured':False}
(job/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
