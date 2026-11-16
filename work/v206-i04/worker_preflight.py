import ast,base64,json,lzma,shutil,sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
repo=Path.cwd();job=repo/'kaggle/jobs/v20-i04-ddp-b-01';plan=json.loads((job/'plan.local.json').read_text());s=''.join(json.loads((job/'kernel/notebook.ipynb').read_text())['cells'][0]['source']);payload=next(x.value for x in ast.walk(ast.parse(s)) if isinstance(x,ast.Constant) and isinstance(x.value,str) and len(x.value)>100000);worker=json.loads(lzma.decompress(base64.b64decode(payload)))['worker']
commands=[]
with tempfile.TemporaryDirectory() as td:
 root=Path(td).resolve();(root/'working').mkdir();planpath=root/'plan.json';planpath.write_text(json.dumps(plan))
 def mapped(value):
  value=str(value)
  return root/value.removeprefix('/kaggle/') if value.startswith('/kaggle/') else Path(value)
 def download(*a,local_dir,**k):
  shutil.copytree(repo/'outputs/handoff/v20/qwen3-tokenizer',local_dir)
 def run(command,**kw):
  commands.append(command)
  if 'torch.distributed.run' in command:
   assert '--nproc-per-node=2' in command and '--max-restarts=0' in command
   budget=float(command[command.index('--seconds')+1]);assert 120<budget<=6400
   assert command[-2]=='--seconds' and kw['timeout']==budget+60
  return None
 class Process:
  def __init__(self,command,**kw):commands.append(command);self.command=command
  def wait(self,timeout):assert 0<timeout<=9000;return 0
  def poll(self):return 0
  def terminate(self):raise AssertionError('No failed fake worker')
 namespace={'__name__':'worker_preflight'}
 exec(compile(worker,'pinned-worker','exec'),namespace);namespace['Path']=mapped
 with patch('sys.argv',['worker','--plan',str(planpath)]),patch('subprocess.run',run),patch('subprocess.Popen',Process),patch('huggingface_hub.snapshot_download',download):
  namespace['main']()
 provenance=json.loads((root/'working/input-provenance.json').read_text());assert provenance['train_sources']==100
 train=[x for x in commands if 'torch.distributed.run' in x];assert len(train)==1
 evals=[x for x in commands if 'evaluate' in x];assert len(evals)==2
 report={'job':plan['job'],'exact_pinned_worker_executed_cpu':True,'training_launch':'torch.distributed.run two processes,zero automatic restarts','training_budget_seconds':float(train[0][-1]),'evaluation_shards':2,'all_100_sources_restored':True,'pins':len(provenance['file_pins']),'gpu_executed':False}
(job/'worker-cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
