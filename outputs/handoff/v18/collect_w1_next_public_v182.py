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
for variant in ('a035','a060','soup'):
 predictions=[];traces=[];runs=[];evidence=[]
 for index in (0,1):
  job=Path('outputs/kaggle')/f'v182-w1-next-public-p{index}-01';folder=job/'results-core';pre=json.loads((job/'preflight.json').read_text());package=json.loads((folder/'package.json').read_text());release=json.loads((folder/'release.json').read_text())
  original=json.loads(Path('outputs/handoff/v18/w1-release-02/package/package.json').read_text());expected_files=dict(original['files_sha256']);expected_files['scripts/wiseft_audio.py']=pre['override_script_sha256'];assert package['files_sha256']==expected_files and package['config']==original['config'];assert sha(folder/'package.json')==release['package_sha256']
  base=folder/f'measurements/{variant}/public';p=read_jsonl(base/'predictions.jsonl');t=read_jsonl(base/'predictions.traces.jsonl');run=json.loads((base/'predictions.run.json').read_text());expected=shard_ids(ids,index)
  assert run['status']=='complete' and run['mode']=='live-audio-test' and run['samples']==317 and run['transcripts_sha256'] is None
  assert run['dataset_sha256']==pre['panel_sha256'];assert run['source_sha256']==package['files_sha256'];assert run['config']['package_sha256']==sha(folder/'package.json');assert run['config']['controller']==package['config']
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
 result={'id':'W1-'+variant,'time':datetime.datetime.now().astimezone().isoformat(),'samples':634,'provenance_verified':True,'s2':metrics,'s2_gate':s2_gate(reference,metrics),'full_label_free':full,'evidence':evidence,'a152':'pending','public_score':None,'s1':'not-required-v18.2','ready_to_submit':True,'note':'v18.2 public probe; A152 guard determines promotion, public score pending.'}
 Path(f'outputs/handoff/v18/w1-{variant}-public-report.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:result[k] for k in ('id','samples','s2','s2_gate','full_label_free','ready_to_submit')}))

 from make_submission import make_submission
 from validate_submission import validate
 target=Path('outputs/submissions')/f'v18-w1-{variant}-01';target.mkdir(exist_ok=False)
 for name,records in [('predictions.jsonl',predictions),('predictions.traces.jsonl',traces)]:
  (target/name).write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in records))
 conversion=make_submission(target/'predictions.jsonl',target/'submission.jsonl',root)
 validation=validate(target/'submission.jsonl',root,traces=target/'predictions.traces.jsonl')
 assert conversion['do_nothing_fills']==0 and validation['lines']==634
 (target/'validation.json').write_text(json.dumps({'conversion':conversion,'validation':validation,'source_evidence':evidence,'a152':'pending','public_score':None},indent=2)+'\n')
 (target/'description.txt').write_text(f'LifeMate v18 W1 {variant}: frozen C1+C19 and ASR2, fixed global weight interpolation. 634 actual-call rows, zero fills. Public probe under v18.2; A152 regression guard required for promotion. No public labels or predictions used for training.\n')
 print(json.dumps({'variant':variant,'conversion':conversion,'validation':validation}))
