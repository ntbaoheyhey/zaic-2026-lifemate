"""Inspect already completed W1 shards without new inference or submission export."""
import json,sys,hashlib,datetime
from pathlib import Path
sys.path[:0]=['scripts','src']
from lifemate.data import read_jsonl
from submission_entrypoint import validate_predictions
from v18_gate_funnel import s2_metrics,s2_gate
from kaggle_public_shards import shard_ids
root=Path('/Users/bao/Downloads/train+public_test');inputs=read_jsonl(root/'public_test/public_test.jsonl');ids=[r['id'] for r in inputs]
frozen=json.loads(Path('outputs/handoff/v18/s2-frozen-160.json').read_text());fixed=frozen['ids']
apps={a['id'] for a in json.loads((root/'train/train_tools_catalog.json').read_text())['apps']}
reference_paths=list(Path('outputs/kaggle').glob('v181-s2*/**/s2-report.json'));assert len(reference_paths)==1,reference_paths
reference=json.loads(reference_paths[0].read_text())['metrics']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for variant in ('a050','a070','a085'):
 predictions=[];traces=[];runs=[];evidence=[]
 for index in (0,1):
  job=Path('outputs/kaggle')/f'v18-w1-batch-public-p{index}-02';folder=job/'results-core';pre=json.loads((job/'preflight.json').read_text());package=json.loads((folder/'package.json').read_text());release=json.loads((folder/'release.json').read_text())
  assert sha(folder/'package.json')==pre['package_sha256'];assert sha(folder/'release.json')==pre['release_sha256']
  base=folder/f'measurements/{variant}/public';p=read_jsonl(base/'predictions.jsonl');t=read_jsonl(base/'predictions.traces.jsonl');run=json.loads((base/'predictions.run.json').read_text());expected=shard_ids(ids,index)
  assert run['status']=='complete' and run['mode']=='live-audio-test' and run['samples']==317 and run['transcripts_sha256'] is None
  assert run['dataset_sha256']==pre['panel_sha256'];assert run['source_sha256']==package['files_sha256'];assert run['config']['package_sha256']==pre['package_sha256'];assert run['config']['controller']==package['config']
  assert validate_predictions(p,t,expected)['unknown_state_hashes']==0
  for row in t:
   assert not row.get('execution_error');assert row['watchdog_seconds']==30
   assert row.get('weight_variant')==variant or row['timed_out']
  if runs:
   for key in ('source_sha256','models'):assert run[key]==runs[0][key]
   for key in ('controller','device','package_sha256'):assert run['config'][key]==runs[0]['config'][key]
  predictions+=p;traces+=t;runs.append(run);evidence.append({'job':job.name,'predictions_sha256':sha(base/'predictions.jsonl'),'traces_sha256':sha(base/'predictions.traces.jsonl'),'run_sha256':sha(base/'predictions.run.json')})
 assert validate_predictions(predictions,traces,ids)['unknown_state_hashes']==0
 metrics=s2_metrics([r for r in predictions if r['id'] in fixed],[r for r in traces if r['id'] in fixed],[r for r in inputs if r['id'] in fixed],apps,fixed)
 full=s2_metrics(predictions,traces,inputs,apps,ids)
 result={'id':'W1-'+variant,'time':datetime.datetime.now().astimezone().isoformat(),'samples':634,'provenance_verified':True,'s2':metrics,'s2_gate':s2_gate(reference,metrics),'full_label_free':full,'evidence':evidence,'a152':None,'public_score':None,'s1':'pending','ready_to_submit':False,'note':'Existing pre-v18.1 inference only. Complete S1 still required; no public score or A152 quality claim.'}
 Path(f'outputs/handoff/v18/w1-{variant}-public-report.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:result[k] for k in ('id','samples','s2','s2_gate','full_label_free','ready_to_submit')}))
