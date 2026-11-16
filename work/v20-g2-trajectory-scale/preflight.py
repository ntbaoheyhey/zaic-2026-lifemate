import base64,hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
from unittest.mock import patch
RealPath=type(Path.cwd())
sys.path.insert(0,'scripts')
from v20_teacher import public_task
job=Path('kaggle/jobs/v20-g2-trajectories-01')
outer=''.join(json.loads((job/'kernel/notebook.ipynb').read_text())['cells'][0]['source'])
restored=0
for timeout in (False,True):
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
    if timeout==7140 and mode:raise subprocess.TimeoutExpired('stub',timeout)
    return 0
  mode=timeout
  with patch('pathlib.Path',mapped),patch('subprocess.Popen',return_value=Process()),patch('os.killpg',side_effect=lambda *a:calls.append(a)):
   try:exec(compile(outer,'exact-notebook','exec'),{})
   except RuntimeError:
    assert timeout
  result=json.loads((root/'kaggle/working/wall-result.json').read_text())
  assert result['exit_code']==(124 if timeout else 0)
  assert result['hard_budget_seconds']==7200
  assert bool(calls)==timeout
  plan=json.loads((root/'kaggle/temp/v20_teacher_plan.json').read_text())
  assert plan['job']=='v20-g2-trajectories-01'
  for name,value in plan['files'].items():
   blob=base64.b64decode(value);assert hashlib.sha256(blob).hexdigest()==plan['pins'][name]
   if name.endswith('.py'):compile(blob,name,'exec')
  worker=(root/'kaggle/temp/v20_teacher_worker.py').read_text()
  prefix=worker.split("with (out/'install.log').open('x') as log:")[0]
  with patch('pathlib.Path',mapped),patch.object(sys,'argv',['worker',str(root/'kaggle/temp/v20_teacher_plan.json')]):
   exec(compile(prefix,'exact-restore','exec'),{})
  stage=root/'kaggle/temp/v20-g2-trajectories-01'
  for name,pin in plan['pins'].items():assert hashlib.sha256((stage/name).read_bytes()).hexdigest()==pin
  tasks=json.loads((stage/'bundle/tasks.json').read_text());assert len(tasks)==200
  assert all(set(t)==set(public_task(t)) for t in tasks)
  assert not (stage/'bundle/rewrite-requests.json').exists()
  assert '--trajectories-only' in worker
  restored=len(plan['pins'])
receipt={'status':'PASS','exact_notebook_bootstrap':True,'absent_temp_directory':True,'normal_and_timeout_paths':True,'restored_file_pins':restored,'slots':200,'hard_wall_seconds':7200,'gpu_launch':False}
Path('outputs/handoff/v20/g2-trajectories-01/cpu-preflight.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt))
