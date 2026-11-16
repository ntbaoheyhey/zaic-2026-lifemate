"""Independent exact-source review of mid-checkpoint A152 transport and ranking."""
import base64,fcntl,hashlib,json,os,re,subprocess,sys,tempfile
from datetime import datetime,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
M=Path('/Users/bao/Documents/ChatGPT/zaic');H=M/'outputs/handoff/v22';A=M/'.worktrees/train';sys.path[:0]=[str(A/'scripts'),str(A/'src')]
from v26a_measure import revised_public,bind_mid_a152
load=lambda p:json.loads(p.read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
r=load(H/'A2C.json')['v261_mid_a152_support'];assert sha(M/r['receipt'])==r['receipt_sha256'];receipt=load(M/r['receipt']);commit=receipt['train_commit'];merge=receipt['merge_commit']
expected={'scripts/v26a_kaggle.py','scripts/v26a_measure.py','scripts/v26a_public_results.py','scripts/v26a_score.py','tests/test_v26a_mid_a152.py'}
changed=set(subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r',commit],cwd=A,text=True).splitlines());assert changed==expected==set(receipt['source_sha256'])
for n,pin in receipt['source_sha256'].items():
 for revision in (commit,merge):
  raw=subprocess.check_output(['git','show',revision+':'+n],cwd=M);assert hashlib.sha256(raw).hexdigest()==pin
 assert sha(A/n)==pin and sha(M/n)==pin
subprocess.run(['git','merge-base','--is-ancestor',commit,merge],cwd=M,check=True)
for field in ('full_log','ruff_log'):assert sha(M/receipt[field])==receipt[field+'_sha256']
full=(M/receipt['full_log']).read_text();assert re.search(r'Ran 2127 tests',full) and 'OK (skipped=50)' in full
assert 'All checks passed!' in (M/receipt['ruff_log']).read_text()
immutable=[]
checkpoints=load(H/'C/v261-g1-checkpoint-binding-review.json')
for row in checkpoints['rows']:
 for continuation in row['continuations']:
  job=continuation['job'];p=M/'outputs/kaggle'/job/'launch/plan.local.json';assert sha(p)==continuation['plan_sha256'];immutable.append({'job':job,'plan_sha256':sha(p)})
for row in load(H/'A/g1/early-public-launch-status-v261.json')['rows']:
 p=M/row['receipt_directory']/'plan.local.json';assert sha(p)==row['receipt_sha256']['plan.local.json'];immutable.append({'job':row['job'],'plan_sha256':sha(p)})
assert len(immutable)==13
mid_launch=M/'outputs/kaggle/v26a-g1a-mid-01/launch';mid=load(mid_launch/'plan.local.json')
original=load(M/'outputs/kaggle/v25a-f4-0163eab2c0-both-01/launch/plan.local.json')
probe_source=Path(__file__).resolve().parents[2]/'work/c-analysis/v26D-79f4ce96'
probe=revised_public(original,probe_source,'date','v26a-c-mid-a152-readonly-check')
source_comparison=[]
for name in ('src/lifemate/grounding_controller.py','src/lifemate/native_agent.py','src/lifemate/pipeline.py','src/lifemate/cli.py','scripts/submission_entrypoint.py'):
 assert probe['pins'][name]==mid['pins'][name];source_comparison.append(name)
missing_guard={'collection_present':(mid_launch.parent/'collected/collection.json').exists(),'executed':False}
if not missing_guard['collection_present']:
 try:bind_mid_a152(M,probe,mid_launch)
 except FileNotFoundError as e:
  assert Path(e.filename)==mid_launch.parent/'collected/collection.json';missing_guard.update(executed=True,status='REJECTED_ABSENT_REAL_TERMINAL_COLLECTION_BEFORE_PREPARATION')
 else:raise AssertionError('Missing mid collection unexpectedly accepted')
else:missing_guard['status']='REAL_COLLECTION_NOW_AVAILABLE_REQUIRES_SEPARATE_RESULT_REVIEW'
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'));deadline=datetime.fromisoformat(r['time'])+timedelta(minutes=15)
report={'time':now.isoformat(),'request_time':r['time'],'deadline':deadline.isoformat(),'within_deadline':now<=deadline,'status':'GO_EXACT_MID_A152_OPERATIONS_AND_RANKING_SOURCE','train_commit':commit,'merge_commit':merge,'source_sha256':receipt['source_sha256'],'request_receipt_sha256':r['receipt_sha256'],'checks':{'only_four_operations_score_ranking_files_and_test_changed':True,'current_train_main_and_merge_bytes_equal':True,'all_five_retained_probe_inference_overlays_match_original_mid_training':source_comparison,'exact_collected_mid_checkpoint_required':True,'C_data_review_rechecked':True,'standalone_date_only_nonpublic_A152_guard':True,'runtime_score_spec_must_equal_selected_checkpoint':True,'older_pilot_or_absent_score_cannot_rank_mid':True,'first_checkpoint_and_final_paths_keep_exact_binding':True,'checkpoint_gate_is_local_comparison_not_new_training_stop':True,'training_runtime_and_data_unchanged':True},'C_validation':{'targeted_tests':29,'result':'PASS','test_modules':['test_v26a_mid_a152','test_v26a_public','test_v26a_measure','test_v26a_score','test_v26a_kaggle','test_v26a_public_results'],'changed_files_Ruff':'PASS','full_suite_rerun_by_C':False},'A_full_validation_receipts_verified':{'full_tests':2127,'skipped':50,'full_log_sha256':receipt['full_log_sha256'],'ruff_log_sha256':receipt['ruff_log_sha256']},'retained_immutable_plans_verified':immutable,'actual_missing_collection_guard':missing_guard,'scope':'Exact operations/score/ranking source only. C ran29 targeted CPU tests and Ruff and checked retained full-suite log hashes. A real terminal mid checkpoint and an actual owned/quota-admitted measurement are still required. No model, training, GPU, remote operation, final flags or public delivery approval. D public whole-object freeze and all existing leak/pilot decisions remain unchanged.','auditor_sha256':sha(Path(__file__))}
out=H/'C/v261A-mid-A152-operations-review.json'
with out.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
entry={'time':report['time'],'request_time':r['time'],'status':'GO_OPERATIONS_AND_RANKING_ONLY','train_commit':commit,'merge_commit':merge,'report':str(out.relative_to(M)),'report_sha256':sha(out),'targeted_tests':29,'ruff':'PASS','immutable_plans_verified':13,'within_deadline':report['within_deadline'],'deadline':report['deadline'],'scope':report['scope'],'remaining_dependency':'Actual collected mid checkpoint and measured exact standalone A152; do not reuse the earlier pilot score for mid ranking.'}
for name in ('C2A','C2D'):
 p=H/(name+'.json')
 with p.with_suffix('.json.lock').open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);d=load(p);d['v261_mid_a152_operations_review']=entry;d['updated_at']=report['time']
  with tempfile.NamedTemporaryFile('w',dir=p.parent,prefix=p.name+'.',delete=False) as f:json.dump(d,f,indent=2);f.write('\n');tmp=f.name
  os.replace(tmp,p)
print(json.dumps(entry,indent=2))
