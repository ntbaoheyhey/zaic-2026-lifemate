import ast,base64,hashlib,json,lzma
from pathlib import Path
sha=lambda b:hashlib.sha256(b).hexdigest()
jobid='v20-g2-wording-intent-02';root=Path('outputs/handoff/v20/g2-wording-intent-02');job=Path('kaggle/jobs')/jobid
assert not root.exists() and not job.exists()
old=Path('kaggle/jobs/v20-g2-wording-intent-01');nb=json.loads((old/'kernel/notebook.ipynb').read_text());outer=''.join(nb['cells'][0]['source']);blob=max((n.value for n in ast.walk(ast.parse(outer)) if isinstance(n,ast.Constant) and isinstance(n.value,str)),key=len);decoded=json.loads(lzma.decompress(base64.b64decode(blob)));plan=decoded['plan'];assert plan['job']=='v20-g2-wording-intent-01'
root.mkdir();(job/'kernel').mkdir(parents=True)
plan['job']=jobid;config=plan['model'];config.update(planned_gpu_hours=0.44,budget_parent='G2-c batch1 cap4h; intent pilot single schema retry; original cap0.75h aggregate0.7463625h',output_schema='array[2 strings]; generation only; existing exact locks/manual gate')
plan['files']['bundle/teacher.json']=base64.b64encode((json.dumps(config,indent=2)+'\n').encode()).decode()
plan['files']['scripts/v20_wording.py']=base64.b64encode(Path('.worktrees/train/scripts/v20_wording.py').read_bytes()).decode()
plan['pins']={k:sha(base64.b64decode(v)) for k,v in plan['files'].items()}
for n in ['requests.json','teacher.json']:(root/n).write_bytes(base64.b64decode(plan['files']['bundle/'+n]))
assert (root/'requests.json').read_bytes()==Path('outputs/handoff/v20/g2-wording-intent-01/requests.json').read_bytes()
newblob=base64.b64encode(lzma.compress(json.dumps(decoded).encode())).decode();outer=outer.replace(repr(blob),repr(newblob)).replace('wait(timeout=2640)','wait(timeout=1524)').replace("'hard_budget_seconds':2700","'hard_budget_seconds':1584");assert '2640' not in outer and '2700' not in outer
compile(outer,'retry-notebook','exec');nb['cells'][0]['source']=outer.splitlines(True);(job/'kernel/notebook.ipynb').write_text(json.dumps(nb,indent=2)+'\n')
meta=json.loads((old/'kernel/kernel-metadata.json').read_text());meta.update(id='<KAGGLE_OWNER>/zaic26-'+jobid,title='ZAIC26 '+jobid);assert meta['is_private'] is True;(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
receipt={'job':jobid,'variant':'G2-wording-intent-01','retry_of':'v20-g2-wording-intent-01','retry_number':1,'authorization':'section9.5 diagnosed wrong JSON output shape; same fixed50 requests; single retry within original cap','estimate_hours':0.44,'hard_wall_seconds':1584,'slots':50,'request_sha256':sha((root/'requests.json').read_bytes()),'evaluation_labels_uploaded':False,'final_states_uploaded':False,'reference_hashes_uploaded':False,'notebook_sha256':sha((job/'kernel/notebook.ipynb').read_bytes()),'notebook_bytes':(job/'kernel/notebook.ipynb').stat().st_size,'files_sha256':plan['pins'],'pilot_prior_gpu_hours':0.30636250000000054,'pilot_aggregate_reserved':0.7463625000000005,'parent_gpu_hours_prior':2.420943888888889,'aggregate_reserved':2.860943888888889,'gate':'unchanged exact locks plus fixed hash-selected manual>=18/20','fix':'vLLM0.33 StructuredOutputsParams JSON array of exactly2strings; clone generation params; critic unchanged','status':'prepared'}
for p in [root/'preflight.json',job/'preflight.json']:p.write_text(json.dumps(receipt,indent=2)+'\n')
source=Path('work/v20-wording-intent/preflight.py').read_text().replace('v20-g2-wording-intent-01','v20-g2-wording-intent-02').replace('g2-wording-intent-01/cpu-preflight','g2-wording-intent-02/cpu-preflight').replace('2640','1524').replace('2700','1584');Path('work/v20-wording-schema/preflight.py').write_text(source)
print({k:receipt[k] for k in ['job','retry_number','estimate_hours','pilot_aggregate_reserved','aggregate_reserved','notebook_bytes']})
