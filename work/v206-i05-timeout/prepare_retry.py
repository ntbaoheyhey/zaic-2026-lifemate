import ast,base64,copy,hashlib,json,lzma
from pathlib import Path
load=lambda p:json.loads(Path(p).read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
old=Path('kaggle/jobs/v20-i05-specialist-h50-01');job=Path('kaggle/jobs/v20-i05-specialist-h50-02');assert not (Path('outputs/kaggle')/job.name/'launch/push-attempt.json').exists()
plan=load(old/'plan.local.json');plan.update(job=job.name,hard_wall_seconds=1368,suppress_reasoning=True)
for name in ['scripts/v20_specialist_probe.py']:
 content=(Path('.worktrees/train')/name).read_bytes();plan['files'][name]=base64.b64encode(content).decode();plan['pins'][name]=sha(content)
worker=Path('.worktrees/train/scripts/v20_specialist_worker.py').read_text();compile(worker,'retry-worker','exec')
notebook=load(old/'kernel/notebook.ipynb');source=''.join(notebook['cells'][0]['source']);tree=ast.parse(source)
encoded=next(n.value for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str) and len(n.value)>100000)
packed=base64.b64encode(lzma.compress(json.dumps({'plan':plan,'worker':worker}).encode())).decode()
source=source.replace(encoded,packed).replace('2660','1328').replace('2700','1368')
compile(source,'retry-notebook','exec');notebook['cells'][0]['source']=source.splitlines(keepends=True)
meta=load(old/'kernel/kernel-metadata.json');meta['id']='<KAGGLE_OWNER>/zaic26-'+job.name;meta['title']='ZAIC26 '+job.name
assert meta['is_private'] is True
(job/'kernel').mkdir(parents=True,exist_ok=True)
(job/'plan.local.json').write_text(json.dumps(plan,indent=2)+'\n');(job/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n');(job/'kernel/notebook.ipynb').write_text(json.dumps(notebook,indent=2)+'\n')
pre=load(old/'preflight.json');pre.update(job=job.name,estimate_hours=.38,hard_wall_seconds=1368,notebook_sha256=sha((job/'kernel/notebook.ipynb').read_bytes()),worker_sha256=sha(worker.encode()),notebook_bytes=(job/'kernel/notebook.ipynb').stat().st_size,authorization='DECIDED v20.5',attempt=2,original_job='v20-i05-specialist-h50-01',original_cap_hours=.75,prior_gpu_hours=.36256916666666505,suppress_reasoning=True)
(job/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
script=Path('work/v206-i05/preflight.py').read_text().replace("job=repo/'kaggle/jobs/v20-i05-specialist-h50-01'","job=repo/'kaggle/jobs/v20-i05-specialist-h50-02'").replace('<=2700','<=1368').replace("['hard_budget_seconds']==2700","['hard_budget_seconds']==1368")
script=script.replace("receipt=load(root/'working/input-provenance.json');assert receipt['file_pins']==plan['pins']","receipt=load(root/'working/input-provenance.json');assert receipt['file_pins']==plan['pins'];assert receipt['empty_think_suffix'] is True")
script=script.replace("assert len(envs)==2", "assert all('--suppress-reasoning' in c for c in commands if '--shard' in c)\n assert len(envs)==2")
Path('work/v206-i05-timeout/preflight_retry.py').write_text(script)
print(json.dumps({k:pre[k] for k in ['job','attempt','estimate_hours','hard_wall_seconds','notebook_bytes','prior_gpu_hours','original_cap_hours']}))
