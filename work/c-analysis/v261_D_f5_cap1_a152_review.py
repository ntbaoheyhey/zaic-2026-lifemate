"""Bind and independently rescore F5 recovery-cap1 using the exact retained off control."""
import base64,copy,fcntl,hashlib,json,os,subprocess,sys,tempfile
from datetime import datetime,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
BASE=Path(__file__).resolve().parents[2];M=Path('/Users/bao/Documents/ChatGPT/zaic');H=M/'outputs/handoff/v22';KIT=Path('/Users/bao/Downloads/train+public_test')
S=BASE/'work/c-analysis/v26D-79f4ce96';sys.path[:0]=[str(S/'scripts'),str(S/'src'),str(BASE/'scripts')]
from v20_score_g0 import collect_panel,rollout_metric
from v22_assets import expand_assets
from v22_measurement import at_budget
from v26_results import checked_collection,bind_public_measurement
from v26_counters import recovery_counts
from lifemate.data import load_runtime,read_jsonl,tools_from_catalog
load=lambda p:json.loads(p.read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
r=load(H/'D2C.json')['v261_F5_cap1_A152_result'];jobs=[r['job'],r['control_job'],'v26d-f5-a152-recovery-01']
assert sha(M/r['report'])==r['report_sha256']
prior_path=H/'C/v26D-F5-candidate-A152-independent-review.json';assert sha(prior_path)=='80ff12db6cbbc4321d7070b130c60dfaea31e626d0fca2d94cecf784fd3166f2'
prior=load(prior_path);checks={};scores={};panels={};all_ids={};rescored={}
train={x['id']:x for x in read_jsonl(KIT/'train/train.jsonl')};runtime,catalog=load_runtime(KIT,'train'),tools_from_catalog(KIT,'train')
for job in jobs:
 directory,pre,collection=checked_collection(M,job);plan=expand_assets(load(directory/'launch/plan.local.json'),directory/'shared-assets')
 for name,pin in pre['source_overlay_sha256'].items():
  raw=subprocess.check_output(['git','show',r['controller_commit']+':'+name],cwd=M)
  assert hashlib.sha256(raw).hexdigest()==pin and base64.b64decode(plan['files'][name],validate=True)==raw
 score=load(directory/'A152.score.json')
 assert score['spec']==pre['checkpoint_spec'] and score['source_overlay_sha256']==pre['source_overlay_sha256'] and score['collection_sha256']==sha(directory/'collected/collection.json')
 raw=base64.b64decode(plan['files']['g1-evaluation/manifest.json'],validate=True)
 assert hashlib.sha256(raw).hexdigest()==score['spec']['evaluation_manifest_sha256']
 ids=json.loads(raw)['panels']['A152'];assert len(ids)==len(set(ids))==152
 paths=[directory/f'collected/p{i}/A152.jsonl' for i in (0,1)]
 for i,p in enumerate(paths):
  assert [x['id'] for x in read_jsonl(p)]==ids[i*76:(i+1)*76]
  run=load(p.with_suffix('.run.json'));assert run['status']=='complete' and run['watchdog_seconds']==50
 panel=collect_panel(paths,ids);assert panel['complete']
 if job==jobs[0]:
  result=rollout_metric(panel,ids,KIT,train,catalog,runtime)
  assert result['details']==score['details']['details']
  assert at_budget(result,50)==score['at_50'] and at_budget(result,30)==score['at_30']
  rescored[job]={'actual_calls_reexecuted_samples':152,'at_50':at_budget(result,50),'at_30':at_budget(result,30),'all_per_sample_train_scores_match':True}
 else:
  old=prior['measurement_checks'][job]
  assert old['score_sha256']==sha(directory/'A152.score.json') and old['collection_sha256']==score['collection_sha256']
  assert old['source_overlay_sha256']==score['source_overlay_sha256']
  if job==jobs[1]:rescored[job]=prior['independent_A152_reexecution'][job]
 checks[job]={'controller_commit':r['controller_commit'],'plan_sha256':pre['plan_sha256'],'collection_sha256':score['collection_sha256'],'score_sha256':sha(directory/'A152.score.json'),'source_overlay_sha256':pre['source_overlay_sha256'],'collected_files_verified':len(collection['files_sha256']),'expanded_files_verified':len(plan['files'])}
 scores[job]=score;panels[job]=panel;all_ids[job]=ids
assert all(ids==all_ids[jobs[0]] for ids in all_ids.values())
flags=['recover_empty_search','date_table','untranslated_fallback'];left,right=[copy.deepcopy(scores[j]['spec']) for j in jobs[:2]]
assert tuple(left['controller'][k] for k in flags)==(True,False,False) and left['controller']['max_recovery_calls']==1
assert all(not right['controller'].get(k,False) for k in flags)
for spec in (left,right):
 for k in flags+['max_recovery_calls']:spec['controller'].pop(k,None)
assert left==right
assert all(checks[j]['source_overlay_sha256']==checks[jobs[0]]['source_overlay_sha256'] for j in jobs)
cap1,cap3=[copy.deepcopy(scores[j]['spec']) for j in (jobs[0],jobs[2])];assert cap3['controller']['max_recovery_calls']==3
cap1['controller']['max_recovery_calls']=3;assert cap1==cap3
hist={};unknown=0
for trace in panels[jobs[0]]['traces'].values():
 fired,nonempty,missing=recovery_counts(trace);assert fired<=1;unknown+=missing;hist[str(fired)]=hist.get(str(fired),0)+1
assert unknown==0
delta=rescored[jobs[0]]['at_50']['value']-rescored[jobs[1]]['at_50']['value']
assert delta==r['A152_delta']==0.4784688995215163 and delta>=-1.0 and r['A152_gate_pass']
assert scores[jobs[0]]['at_50']['value']==scores[jobs[2]]['at_50']['value']==r['cap3_A152_value']
assert checks[jobs[0]]['collection_sha256']==r['collection_sha256']
identical=sum(panels[jobs[0]]['predictions'][sid]==panels[jobs[2]]['predictions'][sid] for sid in all_ids[jobs[0]])
P=M/'outputs/kaggle'/r['public_job'];pre=load(P/'launch/cpu-preflight.json');assert sha(P/'launch/plan.local.json')==pre['plan_sha256']
bind_public_measurement(pre,scores[jobs[0]],scores[jobs[1]],checks[jobs[0]]['source_overlay_sha256'])
prereview=load(H/'C/v261D-pending-public-prereview.json');row=next(x for x in prereview['rows'] if x['job']==r['public_job']);assert row['plan_sha256']==pre['plan_sha256'] and row['paired_A152_plan_sha256']==checks[jobs[0]]['plan_sha256']
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'));deadline=datetime.fromisoformat(r['time'])+timedelta(minutes=15)
report={'time':now.isoformat(),'request_time':r['time'],'deadline':deadline.isoformat(),'within_deadline':now<=deadline,'status':'GO_EXACT_F5_CAP1_BINDING_A152_GATE_PASS','binding_status':'GO','A152_gate_status':'PASS','candidate_job':jobs[0],'control_job':jobs[1],'controller_commit':r['controller_commit'],'measurement_checks':checks,'independent_A152_reexecution':rescored,'actual_calls_reexecuted_samples':152,'previous_independent_control_samples_reused':152,'reused_control_review':str(prior_path.relative_to(M)),'reused_control_review_sha256':sha(prior_path),'unrounded_delta':delta,'minimum_delta':-1.0,'cap3_comparison':{'job':jobs[2],'only_changed_spec_field':'controller.max_recovery_calls3->1','identical_prediction_rows':identical,'delta_at_50':0.0},'cap1_actual_recovery_count_histogram':hist,'unknown_recovery_execution_count':unknown,'public_job':r['public_job'],'public_plan_sha256':pre['plan_sha256'],'public_result_available':(P/'collected/collection.json').exists(),'scope':'Exact original-controller F5 cap1 source/checkpoint/ASR/off-control binding and152 newly reexecuted train ToolEnv samples. Unchanged off-control152 reused only after exact prior C report and all current evidence hashes match. A152 gate passes; score equals cap3. Completed cap1 public timing, timeout and other delivery gates remain pending. Prior cap3 public NO-GO is unchanged.','no_model_GPU_network':True,'auditor_sha256':sha(Path(__file__))}
out=H/'C/v261D-F5-cap1-A152-independent-review.json'
with out.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
entry={'time':report['time'],'status':report['status'],'report':str(out.relative_to(M)),'report_sha256':sha(out),'job':jobs[0],'control_job':jobs[1],'controller_commit':r['controller_commit'],'unrounded_delta':delta,'gate_pass':True,'actual_calls_reexecuted_samples':152,'previous_independent_control_samples_reused':152,'within_deadline':report['within_deadline'],'deadline':report['deadline'],'scope':report['scope']}
for name in ('C2D','C2A'):
 p=H/(name+'.json')
 with p.with_suffix('.json.lock').open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);d=load(p);d['v261_F5_cap1_A152_review']=entry;d['updated_at']=report['time']
  with tempfile.NamedTemporaryFile('w',dir=p.parent,prefix=p.name+'.',delete=False) as f:json.dump(d,f,indent=2);f.write('\n');tmp=f.name
  os.replace(tmp,p)
print(json.dumps(entry,indent=2))
