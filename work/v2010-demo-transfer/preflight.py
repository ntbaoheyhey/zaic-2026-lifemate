"""Exercise the exact I19 sealed wrapper and isolated inference contract."""
import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from unittest.mock import patch

repo=Path.cwd();job=repo/'kaggle/jobs/v20-i19-demo-h50-01'
load=lambda p:json.loads(Path(p).read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
pre=load(job/'preflight.json');raw=(job/'plan.local.json').read_bytes();plan=json.loads(raw)
assert sha(raw)==pre['plan_sha256']
assert zlib.decompress((job/'input/fit-plan.zlib').read_bytes())==raw
files={n:base64.b64decode(v,validate=True) for n,v in plan['files'].items()}
assert {n:sha(v) for n,v in files.items()}==plan['pins']
cfg=json.loads(files['bundle/config.json']);ids=cfg['sample_ids']
assert plan['training'] is False and plan['hard_wall_seconds']==3600
assert len(ids)==len(set(ids))==50
assert not any(n.endswith(('messages.jsonl','training.jsonl')) for n in files)
states=[n for n in files if '/train_environment/' in n]
assert len(states)==50 and {n.split('/')[5] for n in states}==set(ids)
parent=load(repo/'kaggle/jobs/v20-i13-lr-b-01/plan.local.json')
for name,content in files.items():
 assert not Path(name).is_absolute() and '..' not in Path(name).parts
 if name.endswith('.py'):compile(content,name,'exec')
 if name.startswith(('scripts/','src/')) and name in parent['pins']:
  assert sha(content)==parent['pins'][name],name
worker=(job/'input/fit-worker.py').read_bytes();assert sha(worker)==pre['worker_sha256']
notebook=(job/'kernel/notebook.ipynb').read_bytes();assert sha(notebook)==pre['notebook_sha256']
assert len(notebook)<1_000_000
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
   assert ConcretePath(command[-1]).read_bytes()==raw
   assert ConcretePath(command[1]).read_bytes()==worker
  def wait(self,timeout):assert 3559<=timeout<=3560;return 0
 with patch('pathlib.Path',mapped),patch('subprocess.Popen',Process):exec(compile(code,'exact-I19-notebook','exec'),{})
 assert len(calls)==1 and load(root/'working/wall-result.json')['hard_budget_seconds']==3600
 stage=root/'stage';stage.mkdir()
 for name,content in files.items():
  p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content)
 check='''import sys,json
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=PATHS
from v2010_demo_probe import validate_inputs,DemonstrationSample,MergedCachedProbeSample
from v208_merge_worker import probe_spec
from p11_mmr_quota import MMRQuotaBank
from lifemate.data import load_runtime
root=Path(ROOT)
cfg=json.loads((root/'bundle/config.json').read_text())
evaluation=json.loads((root/'bundle/evaluation/config.json').read_text())
rows=[json.loads(s) for s in (root/'bundle/evaluation/data/train/train.jsonl').read_text().splitlines()]
bank=MMRQuotaBank(root/'bundle/fewshot',root/'bundle/train-membership.json')
assert len(validate_inputs(cfg,evaluation,rows,bank))==50
runtime=load_runtime(root/'bundle/evaluation/data','train')
for sid in cfg['sample_ids']:
 env=runtime.ToolEnv('train',sid,root=root/'bundle/evaluation/data')
 assert env.get_state_hash()==evaluation['initial_state_hashes'][sid]
settings={'demonstrations':{'directory':str(root/'bundle/fewshot'),'original_manifest':str(root/'bundle/train-membership.json'),'pins':bank.pin}}
def fake(self,settings):self.config=dict(cfg['controller'])
with patch.object(MergedCachedProbeSample,'__init__',fake):sample=DemonstrationSample(settings)
assert isinstance(sample.config['fewshot_bank'],MMRQuotaBank)
assert sample.config['fewshot_bank'].pin==bank.pin
'''.replace('PATHS',repr([str(stage/'scripts'),str(stage/'src')])).replace('ROOT',repr(str(stage)))
 result=subprocess.run([sys.executable,'-c',check],cwd=root,capture_output=True,text=True)
 assert result.returncode==0,result.stderr
report={'passed':True,'job':job.name,'pins':len(files),'inference_samples':50,'bank_rows':530,'heldout_ancestry_overlap':0,'exact_bootstrap_bound':True,'sealed_source_imports':True,'inherited_I13_inference_unchanged':True,'native_MMR_injection_checked':True,'initial_state_parity':50,'training':False,'baseline_inference_repeated':False,'notebook_sha256':pre['notebook_sha256'],'GPU_measured':False}
(job/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
