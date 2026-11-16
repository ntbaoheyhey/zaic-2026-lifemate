import ast,base64,lzma,hashlib,json,os
from pathlib import Path
from lifemate.data import load_runtime,read_jsonl
repo=Path('.');code=repo/'.worktrees/train';data=repo/'outputs/handoff/v20/g0-data-03';root=Path(os.environ['LIFEMATE_DATA_ROOT']);runtime=load_runtime(root,'train');raw={r['id']:r for r in read_jsonl(root/'train/train.jsonl')}
load=lambda p:json.loads(Path(p).read_text());sha=lambda v:hashlib.sha256(v).hexdigest()
models=load('configs/models.json');report=load(data/'report.json');selection=load(data/'selection.json')
source=Path('outputs/kaggle/v18-w1-batch-public-p0-02');controller=load(source/'payload/release/package/package.json')['config'];controller['fewshot_token_budget']=0
files={};pending=['v20_g0_cuda','v20_train_core'];seen=set()
while pending:
 n=pending.pop();p=code/'scripts'/(n+'.py')
 if n in seen or not p.is_file():continue
 seen.add(n);files['scripts/'+n+'.py']=p.read_bytes()
 for node in ast.walk(ast.parse(p.read_text())):
  if isinstance(node,ast.ImportFrom) and node.module:pending.append(node.module.split('.')[0])
  if isinstance(node,ast.Import):pending.extend(x.name.split('.')[0] for x in node.names)
for p in (code/'src/lifemate').glob('*.py'):files['src/lifemate/'+p.name]=p.read_bytes()
ids=list(dict.fromkeys(selection['train_ids']+selection['h50_ids']+selection['frozen_panels']['A152']))
eval_cfg=load(data/'evaluation/config.json');eval_cfg['panels']['a152-speed']=selection['frozen_panels']['A152']
for p in (data/'evaluation').rglob('*'):
 if p.is_file() and '__pycache__' not in p.parts:files['bundle/evaluation/'+str(p.relative_to(data/'evaluation'))]=p.read_bytes()
visible=[]
for sid in ids:
 visible.append({k:raw[sid][k] for k in ('id','audio','audio_text','context','history')})
 eval_cfg['initial_state_hashes'][sid]=runtime.ToolEnv('train',sid,root=root).get_state_hash()
 files[f'bundle/evaluation/data/train/train_environment/{sid}/state.json']=(root/f'train/train_environment/{sid}/state.json').read_bytes()
files['bundle/evaluation/config.json']=json.dumps(eval_cfg).encode();files['bundle/evaluation/data/train/train.jsonl']=''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in visible).encode()
messages=[{k:r[k] for k in ['id','messages','tools','first_current_message']} for r in read_jsonl(data/'G0-A.jsonl')]
files['bundle/messages.jsonl']=''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in messages).encode()
for arm,key in [('a','qwen3.5-4b'),('b','qwen3-4b')]:
 jobid='v20-g0-'+arm+'-01';job=Path('kaggle/jobs')/jobid;job.mkdir(parents=True,exist_ok=True);(job/'kernel').mkdir(exist_ok=True)
 cfg={'job':jobid,'variant':'G0-'+arm.upper(),'model':models[key],'controller':controller,'rank':64,'learning_rate':2e-4,'epochs':15,'stop_mean_train_loss':0.05,'seed':'v20-g0','context_limit':16384,'base_precision':'FP16','evaluation_stack':'FP16 base + unmerged FP32 LoRA','teacher_forced_gate':95,'rollout_gate':85,'data_preparation':report['G0-'+arm.upper()],'heldout_overlap':0}
 files['bundle/config.json']=json.dumps(cfg).encode()
 pins={k:sha(v) for k,v in files.items()}
 plan={'job':jobid,'files':{k:base64.b64encode(v).decode() for k,v in files.items()},'pins':pins,'model':models[key],'template_sha256':report['G0-'+arm.upper()]['template_sha256'],'packages':{'torch':'2.11.0','transformers':'5.13.0','peft':'0.21.2','accelerate':'1.12.0','safetensors':'0.8.0','huggingface-hub':'1.10.1','flash-linear-attention':'0.6.0','fla-core':'0.6.0','tokenizers':'0.22.2','numpy':'2.1.3'}}
 worker=(code/'scripts/v20_g0_worker.py').read_text();compile(worker,'worker','exec')
 payload=base64.b64encode(lzma.compress(json.dumps({'worker':worker,'plan':plan}).encode(),preset=9)).decode()
 outer=f'''import os,sys,subprocess,signal,json,time,base64,lzma
from pathlib import Path
started=time.monotonic();payload=json.loads(lzma.decompress(base64.b64decode({payload!r})))
p=Path('/kaggle/temp/v20_g0_worker.py');p.parent.mkdir(parents=True,exist_ok=True);p.write_text(payload['worker'])
plan=Path('/kaggle/temp/g0-plan.json');plan.write_text(json.dumps(payload['plan']))
process=subprocess.Popen([sys.executable,str(p),'--plan',str(plan)],start_new_session=True)
try:code=process.wait(timeout=5360)
except subprocess.TimeoutExpired:
 os.killpg(process.pid,signal.SIGTERM)
 try:process.wait(timeout=5)
 except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
 code=124
Path('/kaggle/working/wall-result.json').write_text(json.dumps({{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'hard_budget_seconds':5400,'complete':code==0}}))
if code:raise RuntimeError('G0 incomplete; preserve checkpoints and measured outcomes')
'''
 compile(outer,jobid,'exec')
 nb={'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':outer.splitlines(True)}],'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}},'nbformat':4,'nbformat_minor':4};(job/'kernel/notebook.ipynb').write_text(json.dumps(nb,indent=2)+'\n')
 meta={'id':'<KAGGLE_OWNER>/zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':[],'competition_sources':[],'kernel_sources':[]};(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
 receipt={'job':jobid,'variant':cfg['variant'],'estimate_hours':1.5,'hard_wall_seconds':5400,'train_sources':100,'max_epochs':15,'base_precision':'FP16','evaluation_stack':'FP16 base + unmerged FP32 LoRA','evaluation_labels_uploaded':False,'final_states_uploaded':False,'heldout_overlap':0,'notebook_sha256':sha((job/'kernel/notebook.ipynb').read_bytes()),'notebook_bytes':(job/'kernel/notebook.ipynb').stat().st_size,'files_sha256':pins,'status':'prepared','speed_scope':'A152 gold text LLM/controller only; audio speed pending'}
 (job/'preflight.json').write_text(json.dumps(receipt,indent=2)+'\n');(job/'plan.local.json').write_text(json.dumps(plan))
 assert receipt['notebook_bytes']<1000000
 print(json.dumps({k:v for k,v in receipt.items() if k!='files_sha256'}))
