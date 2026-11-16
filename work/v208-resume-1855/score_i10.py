import base64,datetime,json,sys
from pathlib import Path
sys.path[:0]=['scripts','src']
from v208_cache_probe import cache_verdict
from v20_score_g0 import collect_panel,rollout_metric,sha
from lifemate.data import load_runtime,read_jsonl,tools_from_catalog
from lifemate.run_io import atomic_json
load=lambda p:json.loads(Path(p).read_text())
job='v20-i10-merge-cache-b-01';oldjob='v20-i08-merge-b-02'
path=Path('kaggle/jobs')/job/'plan.local.json';plan=load(path)
col=Path('outputs/kaggle')/job/'collected';oldcol=Path('outputs/kaggle')/oldjob/'collected'
receipt=load(col/'input-provenance.json');oldplan=load(Path('kaggle/jobs')/oldjob/'plan.local.json')
assert receipt['plan_sha256']==sha(path) and receipt['file_pins']==plan['pins']
assert receipt['adapter_sha256']==plan['adapter_sha256']==oldplan['adapter_sha256']
assert receipt['base_pins']==plan['base_pins']==oldplan['base_pins']
assert load(oldcol/'input-provenance.json')['plan_sha256']==sha(Path('kaggle/jobs')/oldjob/'plan.local.json')
cfg=load(Path('kaggle/jobs')/job/'preflight.json')
bundle=json.loads(base64.b64decode(plan['files']['bundle/config.json']));ids=bundle['probe_ids']
assert ids==json.loads(base64.b64decode(oldplan['files']['bundle/config.json']))['probe_ids']
assert all(plan['pins'][n]==oldplan['pins'][n] for n in plan['pins'] if n.startswith('bundle/evaluation/'))
root=Path('/Users/bao/Downloads/train+public_test');raw={r['id']:r for r in read_jsonl(root/'train/train.jsonl')};runtime=load_runtime(root,'train');catalog=tools_from_catalog(root,'train')
paths={'merged':oldcol/'probe/merged.jsonl','cached':col/'probe/cached.jsonl'}
traces={};panels={}
for arm,path in paths.items():
 panel=collect_panel([path],ids);panels[arm]=rollout_metric(panel,ids,root,raw,catalog,runtime);traces[arm]=[panel['traces'][sid] for sid in ids]
result=cache_verdict(ids,panels,traces,baseline="merged")
result.update(time=datetime.datetime.now().astimezone().isoformat(),job=job,baseline_job=oldjob,plan_sha256=sha(Path('kaggle/jobs')/job/'plan.local.json'),collection_sha256=sha(col/'collection.json'),panels=panels,gpu_hours_actual=load(col/'collection.json')['gpu_hours_actual'])
out=Path('outputs/handoff/v20/i10-merge-cache-b-01-verdict');assert not out.exists();out.mkdir(parents=True);atomic_json(out/'report.json',result)
print(json.dumps({k:v for k,v in result.items() if k!='panels'}),flush=True)
