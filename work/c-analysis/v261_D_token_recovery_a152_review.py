import base64, copy, fcntl, hashlib, json, os, subprocess, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
BASE=Path(__file__).resolve().parents[2]; M=Path('/Users/bao/Documents/ChatGPT/zaic'); H=M/'outputs/handoff/v22'; KIT=Path('/Users/bao/Downloads/train+public_test')
S=BASE/'work/c-analysis/v26D-79f4ce96'
sys.path[:0]=[str(S/'scripts'),str(S/'src'),str(BASE/'scripts')]
from v20_score_g0 import collect_panel, rollout_metric
from v22_assets import expand_assets
from v22_measurement import at_budget
from v26_results import checked_collection, bind_public_measurement
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
load=lambda p:json.loads(p.read_text()); sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
r=load(H/'D2C.json')['v261_token_recovery_A152_result']; jobs=[r['job'],r['control_job'],'v26d-f4-a152-recovery-03']
assert sha(M/r['report'])==r['report_sha256']
train={x['id']:x for x in read_jsonl(KIT/'train/train.jsonl')}; runtime,catalog=load_runtime(KIT,'train'),tools_from_catalog(KIT,'train')
checks={};scores={};panels={};all_ids={};rescored={}
prior_review=load(H/'C/v261D-token-all-A152-independent-review.json')
for job in jobs:
 directory,pre,collection=checked_collection(M,job)
 plan=expand_assets(load(directory/'launch/plan.local.json'),directory/'shared-assets')
 commit=r['controller_commit'] if job in jobs[:2] else '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
 for name,pin in pre['source_overlay_sha256'].items():
  raw=subprocess.check_output(['git','show',commit+':'+name],cwd=M)
  assert hashlib.sha256(raw).hexdigest()==pin
  assert base64.b64decode(plan['files'][name],validate=True)==raw
 score=load(directory/'A152.score.json')
 assert score['spec']==pre['checkpoint_spec'] and score['source_overlay_sha256']==pre['source_overlay_sha256']
 assert score['collection_sha256']==sha(directory/'collected/collection.json')
 raw=base64.b64decode(plan['files']['g1-evaluation/manifest.json'],validate=True)
 assert hashlib.sha256(raw).hexdigest()==score['spec']['evaluation_manifest_sha256']
 ids=json.loads(raw)['panels']['A152'];assert len(ids)==len(set(ids))==152
 paths=[directory/f'collected/p{i}/A152.jsonl' for i in (0,1)]
 for i,p in enumerate(paths):
  assert [x['id'] for x in read_jsonl(p)]==ids[i*76:(i+1)*76]
  run=load(p.with_suffix('.run.json'));assert run['status']=='complete' and run['watchdog_seconds']==50
 panel=collect_panel(paths,ids);assert panel['complete']
 if job==jobs[1]:
  prior_check=prior_review['measurement_checks'][job]
  assert score['collection_sha256']==prior_check['collection_sha256'] and sha(directory/'A152.score.json')==prior_check['score_sha256']
  rescored[job]=prior_review['independent_A152_reexecution'][job]
 if job==jobs[0]:
  result=rollout_metric(panel,ids,KIT,train,catalog,runtime)
  assert result['details']==score['details']['details']
  assert at_budget(result,50)==score['at_50'] and at_budget(result,30)==score['at_30']
  rescored[job]={'actual_calls_reexecuted_samples':152,'at_50':at_budget(result,50),'at_30':at_budget(result,30),'all_per_sample_train_scores_match':True}
 checks[job]={'controller_commit':commit,'plan_sha256':pre['plan_sha256'],'collection_sha256':score['collection_sha256'],'score_sha256':sha(directory/'A152.score.json'),'source_overlay_sha256':pre['source_overlay_sha256'],'collected_files_verified':len(collection['files_sha256']),'expanded_files_verified':len(plan['files'])}
 panels[job]=panel;scores[job]=score;all_ids[job]=ids
assert all(ids==all_ids[jobs[0]] for ids in all_ids.values())
left,right=[copy.deepcopy(scores[j]['spec']) for j in jobs[:2]]
flags=['recover_empty_search','date_table','untranslated_fallback']
assert tuple(left['controller'][k] for k in flags)==(True,False,False) and left['controller']['max_recovery_calls']==3
assert all(not right['controller'].get(k,False) for k in flags)
for spec in (left,right):
 for k in flags+['max_recovery_calls']:spec['controller'].pop(k,None)
assert left==right
assert checks[jobs[0]]['source_overlay_sha256']==checks[jobs[1]]['source_overlay_sha256']
assert scores[jobs[0]]['spec']==scores[jobs[2]]['spec']
delta=rescored[jobs[0]]['at_50']['value']-rescored[jobs[1]]['at_50']['value']
assert delta==r['A152_delta']==0.23923444976074393 and delta>=-1.0 and r['A152_gate_pass']
assert scores[jobs[0]]['at_50']['value']==scores[jobs[2]]['at_50']['value']==r['original_recovery_A152_value']
identical=sum(panels[jobs[0]]['predictions'][sid]==panels[jobs[2]]['predictions'][sid] for sid in all_ids[jobs[0]])
assert 0<=identical<=152
assert checks[jobs[0]]['collection_sha256']==r['collection_sha256']
public_job=r['public_job'];public=M/'outputs/kaggle'/public_job
public_pre=load(public/'launch/cpu-preflight.json');assert sha(public/'launch/plan.local.json')==public_pre['plan_sha256']
bind_public_measurement(public_pre,scores[jobs[0]],scores[jobs[1]],checks[jobs[0]]['source_overlay_sha256'])
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'));deadline=datetime.fromisoformat(r['time'])+timedelta(minutes=15)
report={'time':now.isoformat(),'request_time':r['time'],'deadline':deadline.isoformat(),'within_deadline':now<=deadline,'status':'GO_EXACT_BINDING_A152_GATE_PASS','binding_status':'GO','A152_gate_status':'PASS','candidate_job':jobs[0],'control_job':jobs[1],'controller_commit':r['controller_commit'],'measurement_checks':checks,'independent_A152_reexecution':rescored,'actual_calls_reexecuted_samples':152,'previous_independent_control_samples_reused':152,'unrounded_delta':delta,'minimum_delta':-1.0,'prior_original_recovery_identical_predictions':identical,'public_job':public_job,'public_plan_sha256':public_pre['plan_sha256'],'public_result_available':(public/'collected/collection.json').exists(),'scope':'Exact source/config/checkpoint/ASR/control binding and independent train ToolEnv rescoring. Candidate152 rescored here; the unchanged off-control152 reuses the pinned preceding C review. A152 delta+0.23923444976074393 passes; score is unchanged versus original recovery-only. The exact public plan matches, but completed public gates and CN-5 selection remain pending. No public delivery or final-flags approval.','no_model_GPU_network':True,'auditor_sha256':sha(Path(__file__))}
out=H/'C/v261D-token-recovery-A152-independent-review.json'
with out.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
entry={'time':report['time'],'status':report['status'],'report':str(out.relative_to(M)),'report_sha256':sha(out),'job':jobs[0],'control_job':jobs[1],'controller_commit':r['controller_commit'],'unrounded_delta':delta,'gate_pass':True,'actual_calls_reexecuted_samples':152,'previous_independent_control_samples_reused':152,'within_deadline':report['within_deadline'],'deadline':report['deadline'],'scope':report['scope']}
for name in ('C2D','C2A'):
 p=H/(name+'.json')
 with p.with_suffix('.json.lock').open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);d=load(p);d['v261_token_recovery_A152_review']=entry;d['updated_at']=report['time']
  with tempfile.NamedTemporaryFile('w',dir=p.parent,prefix=p.name+'.',delete=False) as f:json.dump(d,f,indent=2);f.write('\n');tmp=f.name
  os.replace(tmp,p)
print(json.dumps(entry,indent=2))
