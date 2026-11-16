import base64,json,sys
from pathlib import Path
sys.path[:0]=['scripts','src']
from v20_score_g0 import collect_panel,encoded_json,fit_verdict,rollout_metric,sha,teacher_metric
from lifemate.data import load_runtime,read_jsonl,tools_from_catalog
from lifemate.run_io import atomic_json
job='v20-f1-i10-eval-01';collected=Path('outputs/kaggle')/job/'collected';out=Path('outputs/handoff/v20/f1-i10-eval-01-verdict')
assert not out.exists(),'Preserve existing verdict'
plan_path=Path('kaggle/jobs')/job/'plan.local.json';plan=json.loads(plan_path.read_text());receipt=json.loads((collected/'input-provenance.json').read_text())
assert receipt['job']==job and receipt['plan_sha256']==sha(plan_path) and receipt['file_pins']==plan['pins']
assert receipt['model']==plan['model'] and receipt['adapter_sha256']==plan['adapter_sha256'] and receipt['base_pins']==plan['base_pins']
assert plan['initiative']=='F1-I10' and plan['training'] is False and plan['checkpoint']=='epoch-006/fit/adapter'
parent_path=Path('kaggle/jobs')/plan['parent_job']/'plan.local.json';assert sha(parent_path)==plan['parent_plan_sha256']
trained=json.loads(Path('outputs/kaggle/v20-f1-b-01/collected/epoch-006/fit/training.json').read_text())
assert trained['adapter_sha256']==plan['adapter_sha256'] and trained['epochs'][-1]['epoch']==6
config=encoded_json(plan,'bundle/config.json');ev=encoded_json(plan,'bundle/evaluation/config.json')
assert config['evaluation_only'] and config['inference_transform']=='untied-merge-cache-i10'
assert len(set(config['source_ids']))==100 and not set(config['source_ids'])&set(config['excluded_ancestry'])
for n,b in plan['files'].items():assert __import__('hashlib').sha256(base64.b64decode(b)).hexdigest()==plan['pins'][n]
prepared=read_jsonl('outputs/handoff/v20/g0-data-03/G0-B.jsonl')
expected={r['id']:{s['message_index']:s['message_index']>=r['first_current_message'] for s in r['spans']} for r in prepared}
assert set(expected)==set(config['source_ids'])==set(ev['panels']['train100'])
root=Path('/Users/bao/Downloads/train+public_test');raw={r['id']:r for r in read_jsonl(root/'train/train.jsonl')}
runtime=load_runtime(root,'train');catalog=tools_from_catalog(root,'train');probe=collected/'probe'
teacher=teacher_metric(collect_panel([probe/'teacher-forced.jsonl'],list(expected)),expected)
panels={name:rollout_metric(collect_panel([probe/(name+'.jsonl')],ev['panels'][name]),ev['panels'][name],root,raw,catalog,runtime) for name in ('train100','h50')}
result={'job':job,'parent_job':plan['parent_job'],'epoch':6,'plan_sha256':sha(plan_path),'checkpoint_adapter_sha256':plan['adapter_sha256'],'status':fit_verdict(teacher,panels['train100']),'teacher_forced':teacher,'panels':panels,'training':False,'inference_transform':'untied-merge-cache-i10','promotion':False}
out.mkdir(parents=True)
atomic_json(out/'report.json',result)
print(json.dumps({'job':job,'status':result['status'],'teacher_forced':teacher,'panels':{n:{k:v for k,v in p.items() if k in ['complete','score','timeouts','execution_errors','median_seconds']} for n,p in panels.items()},'promotion':False}))
