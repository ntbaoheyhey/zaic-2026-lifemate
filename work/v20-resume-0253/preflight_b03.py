import base64,hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from unittest.mock import patch
RealPath=type(Path.cwd());job=Path('kaggle/jobs/v20-g0-b-03');outer=''.join(json.loads((job/'kernel/notebook.ipynb').read_text())['cells'][0]['source']);count=0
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
   try:exec(compile(outer,'b03-exact-notebook','exec'),{})
   except RuntimeError:assert mode
  result=json.loads((root/'kaggle/working/wall-result.json').read_text());assert result['exit_code']==(124 if mode else 0);assert result['hard_budget_seconds']==4860;assert bool(calls)==mode
  plan=json.loads((root/'kaggle/temp/g0-plan.json').read_text());assert plan['job']=='v20-g0-b-03';assert plan==json.loads((job/'plan.local.json').read_text())
  worker=(root/'kaggle/temp/v20_g0_worker.py').read_text();prefix=worker.split('    with (work / "install.log").open("x") as log:')[0]+'\nif __name__ == "__main__":\n    main()\n'
  with patch('pathlib.Path',mapped),patch.object(sys,'argv',['worker','--plan',str(root/'kaggle/temp/g0-plan.json')]):exec(compile(prefix,'b03-restore','exec'),{'__name__':'__main__'})
  stage=root/'kaggle/temp/v20-g0-b-03'
  for name,pin in plan['pins'].items():
   blob=(stage/name).read_bytes();assert hashlib.sha256(blob).hexdigest()==pin
   if name.endswith('.py'):compile(blob,name,'exec')
  count=len(plan['pins'])
  assert len((stage/'bundle/messages.jsonl').read_text().splitlines())==100
receipt={'status':'PASS','exact_notebook_bootstrap':True,'normal_and_timeout_paths':True,'absent_temp_directory':True,'restored_file_pins':count,'unchanged_source_rows':100,'same_fixed_gates':{'teacher_exact_min':95,'rollout_min':85},'hard_wall_seconds':4860,'gpu_hours_cap':1.35,'aggregate_reserved_hours':1.43325277777778,'source_code':'existing tested train worktree, generic LoRA device alignment also exercised by102 successful A updates','launch_authorized':False,'reason':'Explicit user exception to exhausted B retry must arrive before claim or push.','gpu_launch':False}
(job/'cpu-preflight.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt))
