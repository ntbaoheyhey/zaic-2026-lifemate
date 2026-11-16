import ast,base64,copy,hashlib,json,lzma
from pathlib import Path
repo=Path('.');code=repo/'.worktrees/train'
load=lambda p:json.loads(Path(p).read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
parent=repo/'kaggle/jobs/v20-g0-b-03'
original=load(parent/'plan.local.json')
base_notebook=load(parent/'kernel/notebook.ipynb')
source=''.join(base_notebook['cells'][0]['source'])
old_payload=next(n.value for n in ast.walk(ast.parse(source)) if isinstance(n,ast.Constant) and isinstance(n.value,str) and len(n.value)>100000)
for initiative,suffix,objective,compact in [('I01','current','current',False),('I03','compact','all',True)]:
 jobid=f'v20-{initiative.lower()}-{suffix}-b-01';directory=repo/'kaggle/jobs'/jobid
 assert not directory.exists()
 plan=copy.deepcopy(original);plan['job']=jobid;plan['hard_wall_seconds']=4860
 for key in ['scripts/v20_train_core.py','scripts/v20_g0_cuda.py']:
  raw=(code/key).read_bytes();compile(raw,key,'exec');plan['files'][key]=base64.b64encode(raw).decode();plan['pins'][key]=sha(raw)
 cfg=json.loads(base64.b64decode(plan['files']['bundle/config.json']))
 cfg.update(job=jobid,initiative=initiative,supervision=objective,compact_json=compact,comparison_job='v20-g0-b-03',authorization='USER PRE-APPROVED v20.6')
 if compact:cfg['effective_template_sha256']=load('work/v206-initiatives/i03-compaction.json')['results']['G0-B']['template_sha256']
 raw=json.dumps(cfg).encode();plan['files']['bundle/config.json']=base64.b64encode(raw).decode();plan['pins']['bundle/config.json']=sha(raw)
 for name,encoded in plan['files'].items():assert sha(base64.b64decode(encoded))==plan['pins'][name]
 assert plan['files']['bundle/messages.jsonl']==original['files']['bundle/messages.jsonl']
 assert all(plan['pins'][k]==v for k,v in original['pins'].items() if k.startswith('bundle/evaluation/'))
 worker=(code/'scripts/v20_g0_worker.py').read_text();compile(worker,'worker','exec')
 new_payload=base64.b64encode(lzma.compress(json.dumps({'worker':worker,'plan':plan}).encode(),preset=9)).decode()
 new_source=source.replace(old_payload,new_payload);assert new_source!=source
 compile(new_source,'notebook','exec')
 notebook=copy.deepcopy(base_notebook);notebook['cells'][0]['source']=new_source.splitlines(True)
 (directory/'kernel').mkdir(parents=True)
 notebook_path=directory/'kernel/notebook.ipynb';notebook_path.write_text(json.dumps(notebook,indent=2)+'\n')
 assert notebook_path.stat().st_size<1000000
 meta={'id':'<KAGGLE_OWNER>/zaic26-'+jobid,'title':'ZAIC26 '+jobid,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'dataset_sources':[],'competition_sources':[],'kernel_sources':[]}
 (directory/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
 (directory/'plan.local.json').write_text(json.dumps(plan))
 receipt={'job':jobid,'variant':initiative,'comparison_job':'v20-g0-b-03','estimate_hours':1.35,'hard_wall_seconds':4860,'train_sources':100,'max_epochs':15,'supervision':objective,'compact_json':compact,'base_precision':'FP16','evaluation_stack':'FP16 base + unmerged FP32 LoRA','evaluation_labels_uploaded':False,'final_states_uploaded':False,'heldout_overlap':0,'notebook_sha256':sha(notebook_path.read_bytes()),'worker_sha256':sha(worker.encode()),'notebook_bytes':notebook_path.stat().st_size,'files_sha256':plan['pins'],'status':'prepared','same_training_and_evaluation_messages':True,'teacher_measurement':'all501 assistant targets unchanged','authorization':'USER PRE-APPROVED v20.6','attempt':1}
 (directory/'preflight.json').write_text(json.dumps(receipt,indent=2)+'\n')
 print(json.dumps({k:v for k,v in receipt.items() if k!='files_sha256'}))
