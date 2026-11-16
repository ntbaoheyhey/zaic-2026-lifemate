import base64,hashlib,json,subprocess,sys,tempfile,zlib
from pathlib import Path
from unittest.mock import patch
repo=Path.cwd();job=repo/'kaggle/jobs/v20-i20-tool-h50-02'
load=lambda p:json.loads(Path(p).read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
pre=load(job/'preflight.json');raw=(job/'plan.local.json').read_bytes();plan=json.loads(raw)
assert sha(raw)==pre['plan_sha256'] and zlib.decompress((job/'input/fit-plan.zlib').read_bytes())==raw
files={n:base64.b64decode(v,validate=True) for n,v in plan['files'].items()};assert {n:sha(v) for n,v in files.items()}==plan['pins']
cfg=json.loads(files['bundle/config.json']);ids=cfg['sample_ids'];assert plan['training'] is False and plan['hard_wall_seconds']==3600
assert len(ids)==len(set(ids))==50 and not any(n.endswith(('messages.jsonl','training.jsonl','examples.jsonl')) for n in files)
states=[n for n in files if '/train_environment/' in n];assert len(states)==50 and {n.split('/')[5] for n in states}==set(ids)
parent=load(repo/'kaggle/jobs/v20-i13-lr-b-01/plan.local.json');changed=[]
for name,content in files.items():
 assert not Path(name).is_absolute() and '..' not in Path(name).parts
 if name.endswith('.py'):compile(content,name,'exec')
 if name.startswith(('scripts/','src/')) and name in parent['pins'] and sha(content)!=parent['pins'][name]:
  changed.append(name);assert name in {'scripts/v208_merge_worker.py','scripts/v20_model_download.py'}
worker=(job/'input/fit-worker.py').read_bytes();assert sha(worker)==pre['worker_sha256']
notebook=(job/'kernel/notebook.ipynb').read_bytes();assert sha(notebook)==pre['notebook_sha256'] and len(notebook)<1_000_000
code=''.join(json.loads(notebook)['cells'][0]['source']);ConcretePath=type(Path())
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp);(root/'working').mkdir();(root/'input').mkdir()
 for name in ['fit-plan.zlib','fit-worker.py']:(root/'input'/name).write_bytes((job/'input'/name).read_bytes())
 def mapped(p):
  p=str(p);return root/p.removeprefix('/kaggle/') if p.startswith('/kaggle/') else ConcretePath(p)
 calls=[]
 class Process:
  def __init__(self,command,**kwargs):
   assert kwargs['start_new_session'];calls.append(command);self.pid=1
   assert ConcretePath(command[-1]).read_bytes()==raw and ConcretePath(command[1]).read_bytes()==worker
  def wait(self,timeout):assert 3559<=timeout<=3560;return 0
 with patch('pathlib.Path',mapped),patch('subprocess.Popen',Process):exec(compile(code,'exact-I20-notebook','exec'),{})
 assert len(calls)==1 and load(root/'working/wall-result.json')['hard_budget_seconds']==3600
 stage=root/'stage';stage.mkdir()
 for name,content in files.items():
  p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content)
 check='''import sys,json
from pathlib import Path
sys.path[:0]=PATHS
from v2010_tool_transfer import validate_inputs,validate_source,ExternalToolSample
from v208_merge_worker import probe_spec
from v20_model_download import download_model
from lifemate.data import load_runtime
root=Path(ROOT)
cfg=json.loads((root/'bundle/config.json').read_text())
evaluation=json.loads((root/'bundle/evaluation/config.json').read_text())
rows=[json.loads(s) for s in (root/'bundle/evaluation/data/train/train.jsonl').read_text().splitlines()]
assert len(validate_inputs(cfg,evaluation,rows))==50
plan=json.loads(Path(PLAN).read_text());validate_source(plan);assert probe_spec(plan)==(3600,'v2010_tool_transfer.py')
runtime=load_runtime(root/'bundle/evaluation/data','train')
for sid in cfg['sample_ids']:
 env=runtime.ToolEnv('train',sid,root=root/'bundle/evaluation/data')
 assert env.get_state_hash()==evaluation['initial_state_hashes'][sid]
'''.replace('PATHS',repr([str(stage/'scripts'),str(stage/'src')])).replace('ROOT',repr(str(stage))).replace('PLAN',repr(str(job/'plan.local.json')))
 result=subprocess.run([sys.executable,'-c',check],cwd=root,capture_output=True,text=True);assert result.returncode==0,result.stderr
report={'passed':True,'job':job.name,'pins':len(files),'inference_samples':50,'exact_bootstrap_bound':True,'sealed_source_imports':True,'changed_inherited_source':changed,'initial_state_parity':50,'training':False,'baseline_inference_repeated':False,'notebook_sha256':pre['notebook_sha256'],'GPU_measured':False}
(job/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
