import ast,base64,hashlib,json,math,subprocess,sys,tempfile
from pathlib import Path
from unittest.mock import patch
RealPath=type(Path.cwd());job=Path('kaggle/jobs/v20-g0-r-03')
outer=''.join(json.loads((job/'kernel/notebook.ipynb').read_text())['cells'][0]['source'])
plan=json.loads((job/'plan.local.json').read_text());pre=json.loads((job/'preflight.json').read_text())
for mode in (False,True):
 with tempfile.TemporaryDirectory() as temp:
  root=Path(temp).resolve();(root/'kaggle/working').mkdir(parents=True)
  def mapped(*args):
   if args and str(args[0]).startswith('/kaggle/'):
    return RealPath(root/str(args[0]).lstrip('/'),*args[1:])
   return RealPath(*args)
  calls=[]
  class Process:
   pid=999999
   def wait(self,timeout=None):
    if timeout==4820 and mode:raise subprocess.TimeoutExpired('stub',timeout)
    return 0
  with patch('pathlib.Path',mapped),patch('subprocess.Popen',return_value=Process()),patch('os.killpg',side_effect=lambda *args:calls.append(args)):
   try:exec(compile(outer,'r03-exact-notebook','exec'),{})
   except RuntimeError:assert mode
  result=json.loads((root/'kaggle/working/wall-result.json').read_text())
  assert result['exit_code']==(124 if mode else 0) and result['hard_budget_seconds']==4860 and bool(calls)==mode
  assert json.loads((root/'kaggle/temp/g0-r-plan.json').read_text())==plan
  worker=(root/'kaggle/temp/v20_g0_r_worker.py').read_bytes()
  assert hashlib.sha256(worker).hexdigest()==pre['worker_sha256']
  ns={'__name__':'r03_preflight'};exec(compile(worker,'embedded-worker','exec'),ns)
  original={'config':{'fewshot_token_budget':1024,'timeout':30},'fewshot':{'directory':'demos'},'retrieval_arms':{},'merged_checkpoints':{'model':'old','asr':'asr2'}}
  metadata=ns['evaluation_metadata'](original,plan['metadata'])
  cfgsource=base64.b64decode(plan['files']['scripts/submission_entrypoint.py']).decode()
  tree=ast.parse(cfgsource);nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='runtime_config'];assert len(nodes)==1
  cfg_ns={'math':math, 'BOOLEAN_FLAGS':next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='BOOLEAN_FLAGS' for t in n.targets))};exec(compile(ast.Module(body=nodes,type_ignores=[]),'pinned-runtime-config','exec'),cfg_ns)
  config=cfg_ns['runtime_config'](metadata['config'])
  assert config['timeout']==30 and config['fewshot_token_budget']>0 and 'fewshot' not in metadata and 'retrieval_arms' not in metadata
for files,pins in [('files','file_pins'),('gold_files','gold_pins')]:
 for name,encoded in plan[files].items():
  blob=base64.b64decode(encoded);assert hashlib.sha256(blob).hexdigest()==plan[pins][name]
  if name.endswith('.py'):compile(blob,name,'exec')
old=json.loads(Path('kaggle/jobs/v20-g0-r-02/plan.local.json').read_text())
assert {k:v for k,v in old.items() if k not in ['job','hard_wall_seconds']}=={k:v for k,v in plan.items() if k not in ['job','hard_wall_seconds']}
r={'status':'PASS','normal_and_timeout_bootstrap':True,'pinned_runtime_config_accepts_metadata':True,'demos_disabled':True,'source_pins':len(plan['file_pins']),'gold_input_pins':len(plan['gold_pins']),'original_checkpoint_unchanged':True,'original_panels_and_alphas_unchanged':True,'budget_hours':1.35,'aggregate_reserved_hours':pre['aggregate_reserved_hours'],'worker_sha256':pre['worker_sha256'],'notebook_sha256':pre['notebook_sha256']}
(job/'cpu-preflight.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
