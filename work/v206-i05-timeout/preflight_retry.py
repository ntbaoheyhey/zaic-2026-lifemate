import ast,base64,copy,hashlib,json,lzma,shutil,sys,tempfile
from pathlib import Path
from unittest.mock import patch
repo=Path.cwd();job=repo/'kaggle/jobs/v20-i05-specialist-h50-02';load=lambda p:json.loads(Path(p).read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
plan=load(job/'plan.local.json');pre=load(job/'preflight.json');source=''.join(load(job/'kernel/notebook.ipynb')['cells'][0]['source']);encoded=next(x.value for x in ast.walk(ast.parse(source)) if isinstance(x,ast.Constant) and isinstance(x.value,str) and len(x.value)>100000);payload=json.loads(lzma.decompress(base64.b64decode(encoded)));assert payload['plan']==plan and sha(payload['worker'].encode())==pre['worker_sha256'];assert pre['notebook_sha256']==sha((job/'kernel/notebook.ipynb').read_bytes())
commands=[];envs=[]
with tempfile.TemporaryDirectory() as td:
 root=Path(td).resolve();(root/'working').mkdir();planpath=root/'plan.json';planpath.write_text(json.dumps(plan))
 def mapped(value):return root/str(value).removeprefix('/kaggle/') if str(value).startswith('/kaggle/') else Path(value)
 def download(*args,local_dir,**kw):
  assert args[0]==plan['model']['base_model'] and kw['revision']==plan['model']['base_revision'];shutil.copytree(repo/'work/v206-i05/tokenizer',local_dir)
 def run(command,**kw):commands.append(command);return None
 class Process:
  def __init__(self,command,**kw):commands.append(command);envs.append(kw['env'])
  def wait(self,timeout):assert 0<timeout<=1368;return 0
  def poll(self):return 0
  def terminate(self):raise AssertionError('No failed fake worker')
 ns={'__name__':'pinned_worker'};exec(compile(payload['worker'],'pinned-worker','exec'),ns);ns['Path']=mapped
 with patch('sys.argv',['worker','--plan',str(planpath)]),patch('subprocess.run',run),patch('subprocess.Popen',Process),patch('huggingface_hub.snapshot_download',download):ns['main']()
 receipt=load(root/'working/input-provenance.json');assert receipt['file_pins']==plan['pins'];assert receipt['empty_think_suffix'] is True
 assert all('--suppress-reasoning' in c for c in commands if '--shard' in c)
 assert len(envs)==2 and {e['CUDA_VISIBLE_DEVICES'] for e in envs}=={'0','1'}
 assert all(e['HF_HUB_OFFLINE']=='1' and e['TRANSFORMERS_OFFLINE']=='1' for e in envs)
 stage=root/'temp'/plan['job'];sys.path[:0]=[str(stage/'scripts'),str(stage/'src')]
 from v20_specialist_probe import panel_rows
 rows,manifest=panel_rows(stage/'bundle');frozen=json.loads(base64.b64decode(load(repo/'kaggle/jobs/v20-g0-b-03/plan.local.json')['files']['bundle/evaluation/config.json']))['panels']['h50'];assert [r['id'] for r in rows]==frozen
 tests=0
 for mutation in ['foreign','duplicate','label']:
  path=stage/'bundle/data/train/train.jsonl';original=path.read_text();bad=copy.deepcopy(rows)
  if mutation=='foreign':bad[0]['id']='foreign'
  if mutation=='duplicate':bad[0]=bad[1]
  if mutation=='label':bad[0]['final_state']={}
  path.write_text(''.join(json.dumps(r)+'\n' for r in bad))
  try:panel_rows(stage/'bundle')
  except ValueError:tests+=1
  else:raise AssertionError('Invalid panel accepted')
  path.write_text(original)
 bad=copy.deepcopy(plan);bad['files'][next(iter(bad['files']))]=base64.b64encode(b'changed').decode()
 try:ns['unpack'](bad,root/'tampered')
 except ValueError:tests+=1
 else:raise AssertionError('Changed bytes accepted')
 bad={'files':{'../escape':base64.b64encode(b'x').decode()},'pins':{'../escape':sha(b'x')}}
 try:ns['unpack'](bad,root/'escape-test')
 except ValueError:tests+=1
 else:raise AssertionError('Traversal accepted')
with tempfile.TemporaryDirectory() as td:
 root=Path(td);(root/'working').mkdir()
 class BootstrapProcess:
  pid=1234
  def wait(self,timeout):assert 0<timeout<=1368;return 0
 with patch('pathlib.Path',lambda value:root/str(value).removeprefix('/kaggle/')),patch('subprocess.Popen',return_value=BootstrapProcess()):exec(compile(source,'notebook','exec'),{})
 assert load(root/'temp/g0-plan.json')==plan and load(root/'working/wall-result.json')['hard_budget_seconds']==1368
result={'job':plan['job'],'notebook_sha256':pre['notebook_sha256'],'bootstrap_pass':True,'exact_worker_cpu_execution':True,'input_pins':len(plan['pins']),'frozen_h50_identity':True,'sources':50,'evaluation_shards':2,'offline_inference':True,'negative_integrity_checks':tests,'gpu_executed':False}
(job/'cpu-preflight.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
