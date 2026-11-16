import hashlib
import json
import os
import subprocess
import statistics
import sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0, 'scripts')
from autopilot_state import append_experiment, atomic_write, now, update_state
from check_gates import latency_ok

V=Path('.codex-orchestrator/verification/T008-final-01')
load=lambda p:json.loads(Path(p).read_text())
def sha(p):
    with Path(p).open('rb') as h:
        return hashlib.file_digest(h,'sha256').hexdigest()
plan=load('research/lifemate/g1-confirmation-plan-01.json')
integrity=load(V/'candidate-integrity.json')
before=load(V/'before.json')
run=load('outputs/g1-c1-dev-b-gold-01.run.json')
metrics=load('outputs/g1-c1-dev-b-gold-01.metrics.json')
pair=load('outputs/g1-baseline-vs-c1-dev-b-01.json')
a=load(plan['dev_a_report'])
gate=load('research/lifemate/g1-v3-gate-01.json')
legacy=load('research/lifemate/g1-legacy-gate-01.json')
s=load('outputs/autopilot-state.json')
assert integrity['passed'] and metrics['samples']==80 and metrics['missing_predictions']==0
assert s['dev_b_uses']==2 and s['validation_uses']==0 and not gate['passed']
assert 'Ran 228 tests' in (V/'unittest.log').read_text() and (V/'unittest.log').read_text().rstrip().endswith('OK') and 'skipped=' not in (V/'unittest.log').read_text()
assert (V/'ruff-check.log').read_text().strip()=='All checks passed!'
assert '106 files already formatted' in (V/'ruff-format.log').read_text()
assert all(sha(p)==h for p,h in before['protected'].items())
assert all(sha(p)==h for p,h in before['source_live'].items())
assert hashlib.sha256(Path('research/lifemate/experiments.jsonl').read_bytes()[:before['journal_bytes']]).hexdigest()==before['journal_sha256']
assert pair['paired']['bootstrap_repeats']==1000 and pair['paired']['seed']==2026
at=now()
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
c,b=pair['runs']
old,new=a['runs']
timing={k:b[k] for k in ['timeouts','p95_seconds']}
timing['p50_seconds']=statistics.median(d['elapsed_seconds'] for d in metrics['details'])
timing.update(execution_errors=metrics['execution_errors'],wall_seconds=round((datetime.fromisoformat(run['completed_at'])-datetime.fromisoformat(run['created_at'])).total_seconds(),3),platform='Apple M3; cooperative deadline; no CUDA inference',p95_definition='nearest rank, as diagnose_runs.trace_stats')
artifacts={**integrity['artifacts'],'outputs/g1-c1-dev-b-gold-01.metrics.json':{'sha256':sha('outputs/g1-c1-dev-b-gold-01.metrics.json')}}
summary_path='research/lifemate/g1-c1-dev-b-gold-summary-01.json'
decision_path='research/lifemate/g1-decision-01.json'
assert not Path(summary_path).exists() and not Path(decision_path).exists()
provenance={k:run[k] for k in ['commit','working_tree_dirty','source_sha256','models','dataset_sha256','selection_sha256','manifest_sha256','mode','created_at','completed_at']}
summary={'task':'T008','at':at,'run_id':plan['members']['candidate']['id'],'pair_id':plan['pair_id'],'pair_role':'candidate','status':'complete-evaluated','decision':'G1 failed: dev-B relative latency; C1 retained as frozen development fallback with risk','samples':80,'score':metrics['score_with_recorded_timeouts'],'unadjusted_proxy_score':metrics['score'],'state_match_rate':metrics['state_match_rate'],'timing':timing,'config':run['config'],'provenance':provenance,'plan':'research/lifemate/g1-confirmation-plan-01.json','artifacts':artifacts,'integrity':{'passed':True,'checks':len(integrity['checks']),'actual_calls_preserved':True,'executed_calls':integrity['executed_calls']},'evaluation':{'source_snapshot':plan['source_snapshot'],'source_sha256':run['source_sha256'],'metrics_created_once':True,'model_or_inference_reruns':0,'baseline_metrics_reused':True},'budget':{'dev_b_uses':2,'validation_uses':0,'additional_charge':0},'g1_passed':False,'decision_report':decision_path,'tests':{'unittest':228,'skips':0,'ruff':'PASS','format':'PASS'},'evidence':str(V),'limitations':['Gold-transcript train proxy, not official competition score or audio quality.','Measured on M3, not CUDA or a hard-watchdog guarantee.','Never rerun either completed member/config on dev-B.']}
checks={
 'dev_a_gain_at_least_ten':{'passed':a['paired']['delta_points']>=10,'observed':a['paired']['delta_points'],'minimum':10},
 'dev_a_ci95_lower_positive':{'passed':a['paired']['ci95'][0]>0,'ci95':a['paired']['ci95']},
 'dev_a_has_write_improved':{'passed':new['groups']['has_write']['score']>old['groups']['has_write']['score'],'control':old['groups']['has_write']['score'],'candidate':new['groups']['has_write']['score']},
 'dev_a_at_least_twice_noop':{'passed':new['score']>=2*plan['noop_score'],'candidate':new['score'],'noop':plan['noop_score'],'minimum':2*plan['noop_score']},
 'dev_a_relative_latency':{'passed':latency_ok(old,new),'control_timeouts':old['timeouts'],'candidate_timeouts':new['timeouts'],'control_p95_seconds':old['p95_seconds'],'candidate_p95_seconds':new['p95_seconds'],'p95_limit_seconds':old['p95_seconds']+1},
 'dev_b_same_direction_and_gain_at_least_five':{'passed':pair['paired']['delta_points']>=5 and a['paired']['delta_points']>0,'observed':pair['paired']['delta_points'],'minimum':5},
 'dev_b_timeouts_not_increased':{'passed':b['timeouts']<=c['timeouts'],'control':c['timeouts'],'candidate':b['timeouts']},
 'dev_b_p95_at_most_control_plus_one_second':{'passed':b['p95_seconds']<=c['p95_seconds']+1,'control_seconds':c['p95_seconds'],'candidate_seconds':b['p95_seconds'],'limit_seconds':c['p95_seconds']+1,'excess_over_limit_seconds':b['p95_seconds']-c['p95_seconds']-1}
}
assert all(v['passed'] for v in checks.values())==gate['passed']
reason='The dev-B score gain is +6.981061 points and clears +5, but timeouts increase from 2 to 4 and P95 increases from 27.8943s to 29.3970s (limit 28.8943s). The pre-registered v3 relative guards therefore fail. No configuration is promoted; CLI remains baseline under T008 conditional-switch acceptance. Keep frozen C1 as the v3 fallback for subsequent permitted development with explicit G1 risk.'
decision={'task':'T008','at':at,'rule_version':'v3 sections2.1,7.3; stricter pre-registered dev-B latency guard retained','pair_id':plan['pair_id'],'status':'DECIDED','passed':gate['passed'],'decision':'FAIL_G1_RELATIVE_LATENCY','reason':reason,'checks':checks,'dev_a':{'report':plan['dev_a_report'],'sha256':sha(plan['dev_a_report']),'paired':a['paired'],'control_score':old['score'],'candidate_score':new['score']},'dev_b':{'partition':'dev-B','mode':run['mode'],'samples_per_member':80,'runs':pair['runs'],'paired':pair['paired'],'report':'outputs/g1-baseline-vs-c1-dev-b-01.json','sha256':sha('outputs/g1-baseline-vs-c1-dev-b-01.json'),'bootstrap_note':'1000 paired resamples, seed2026; timeout-adjusted scores. Dev-B CI lower>0 is reported but is not an extra v3 confirmation threshold.'},'gate_reports':{'v3':'research/lifemate/g1-v3-gate-01.json','legacy':'research/lifemate/g1-legacy-gate-01.json'},'legacy_passed':legacy['passed'],'member_summaries':{'control':'research/lifemate/g1-control-dev-b-gold-summary-02.json','candidate':summary_path},'budget':{'dev_b_uses':2,'historical_uses':1,'g1_pair_uses':1,'validation_uses':0,'new_uses_this_completion':0},'default_decision':{'changed':False,'controller':'baseline','experimental_flags':[],'why':'User T008 requires a switch if G1 passes; this candidate fails. No source changes.'},'fallback':{'config':'C1 native, all optional flags OFF','g1_passed':False,'risk':'Unconfirmed dev-B latency; use explicit --controller native for permitted downstream C1 work. Baseline CLI default is preserved.','instruction':'v3 section7.3: continue permitted P3/P4/P5 with C1 risk fallback; do not rerun the same configuration on dev-B.'},'analysis':{'measured':'Dev-A delta+12.871241; dev-B delta+6.981061, CI95[-1.352746,15.299053],13 higher/6 lower/61 equal. Score direction agrees; both dev-B relative latency checks fail.','inference':'Gain attenuates on dev-B and its CI includes zero: possible dev-A overfitting or sampling variation, not established by80 samples. The gate failure is measured latency, not a demonstrated negative score gain.','unknown':'Audio quality, official score, CUDA P95 and hard-watchdog compliance remain unmeasured. No CUDA/G5 pass inferred from M3.'},'provenance':{'plan':'research/lifemate/g1-confirmation-plan-01.json','reservation':'research/lifemate/g1-reservation-01.json','source_snapshot':plan['source_snapshot'],'data_sha256':plan['data_sha256'],'model':plan['model'],'tensor_audit':plan['tensor_audit'],'evaluation_scripts_sha256':{p:sha(p) for p in ['scripts/diagnose_runs.py','scripts/check_gates.py']},'reporting_source_commit':head},'tests':{'unittest':228,'skips':0,'ruff':'PASS','format':'PASS','source_unchanged':True},'evidence':str(V),'next_action':'Proceed with existing T009/T010 G3 and T011 G2; G1 is decided and failed, not pending. Do not reopen P2 or repeat either dev-B member. T008 needs no further model job or default switch.'}
atomic_write(summary_path,summary)
atomic_write(decision_path,decision)
append_experiment('research/lifemate/experiments.jsonl',{'id':summary['run_id'],'pair_id':plan['pair_id'],'pair_role':'candidate','at':at,'partition':'dev-B','commit':head,'inference_commit':run['commit'],'decision':'g1-failed-relative-latency','reason':reason,'samples':80,'score':summary['score'],'unadjusted_proxy_score':summary['unadjusted_proxy_score'],'timing':timing,'config':run['config'],'provenance':provenance,'artifacts':artifacts,'summary':summary_path,'comparison':decision_path,'dev_b_uses':2,'validation_uses':0,'new_heldout_uses':0})
append_experiment('research/lifemate/experiments.jsonl',{'id':plan['pair_id']+'-decision-01','pair_id':plan['pair_id'],'at':at,'partition':'dev-B','commit':head,'decision':'G1-FAIL-retain-C1-risk-no-default-switch','reason':reason,'comparison':decision_path,'v3_gate':'research/lifemate/g1-v3-gate-01.json','legacy_gate':'research/lifemate/g1-legacy-gate-01.json','paired':pair['paired'],'checks':{k:v['passed'] for k,v in checks.items()},'dev_b_uses':2,'validation_uses':0,'new_heldout_uses':0})
def patch(s):
    assert s['dev_b_uses']==2 and s['validation_uses']==0 and 'G1' not in s['gate_passed']
    s['g1_confirmation'].update(status='decided-failed-relative-latency',g1_passed=False,decision=decision_path,decided_at=at,recheck_after_s=0)
    s['g1_confirmation']['members']['candidate'].update(status='complete-evaluated',summary=summary_path,score=summary['score'],timing=timing,completed_at=run['completed_at'],scored_at=at)
    s['g1_pair_reservation']['status']='complete-both-members-evaluated-G1-failed'
    s['best'].update(g1_passed=False,g1_decided=True,dev_b_gold=summary['score'],g1_risk='G1 failed dev-B relative timeout/P95 guards; C1 fallback for explicit permitted downstream work, baseline CLI default retained.',g1_decision=decision_path)
    s['phase']='P4'
    s['pending_gate']='G3'
    for q in s['queue']:
        if q['id']==summary['run_id']:q.update(status='complete-evaluated',completed_at=run['completed_at'],summary=summary_path,decision=decision_path)
    s['next_step']=decision['next_action']
    s['completed_steps'].append('T008-G1-pair-complete-decided-failed-relative-latency')
    s.setdefault('t008_verification_history',[]).append(s['t008_verification'])
    s['t008_verification']={'at':at,'status':'DECIDED_PENDING_COMMIT_PUSH','acceptance':str(V/'acceptance.json'),'candidate_integrity':str(V/'candidate-integrity.json'),'evidence':str(V),'candidate_summary':summary_path,'decision':decision_path,'tests':228,'skips':0,'ruff':'PASS','format':'PASS','source_unchanged':True}
    return s
update_state('outputs/autopilot-state.json',patch)
p=Path('research/lifemate/HANDOFF.md');text=p.read_text();lines=text.splitlines();lines[0]=f'# HANDOFF — cập nhật {at}, RUNNING';text='\n'.join(lines)+'\n'
text=text.replace('P2 controller đã FROZEN vì3 discard liên tiếp; best C1; G1 chưa qua, T008 sở hữu xác nhận tiếp theo.','P2 FROZEN vì3 discard;best C1;T008 G1 đã chốt FAIL latency;tiếp P3/P4/G3 theo v3,không đợi approval.')
text=text.replace('Native rare22.8 so27.0 trên25 mẫu;G1 pair2/6,baseline scored80/80,candidate completed/unscored;eligibility không phải G1 pass.','Native rare22.8 so27.0/25 mẫu;G1 FAIL dev-B latency;C1 fallback có risk,CLI baseline;dev-B2/6,validation0/2.')
start=text.index('## Job model và xác nhận G1\n');end=text.index('## Bước vừa xong\n')
text=text[:start]+'''## Job model và xác nhận G1
T008 G1 DECIDED FAIL;report g1-decision-01.json;v3+legacy gate g1-v3-gate-01.json/g1-legacy-gate-01.json.
Baseline24.518939 vs C1 31.500000:delta+6.981061,CI95[-1.352746,15.299053],13 higher/6 lower/61 equal.
Bootstrap1000 seed2026,timeout-adjusted gold train proxy;80 paired IDs;không official/audio/CUDA quality claim.
5 dev-A checks PASS;dev-B gain>=5 PASS;timeouts4>2 FAIL;P9529.3970>27.8943+1=28.8943 FAIL.
G1 không qua;CLI baseline giữ theo T008 conditional switch;C1 vẫn frozen fallback,flags OFF,risk ghi state/report.
Không rerun cùng config/dev-B;không mở lại P2;tiếp existing T009/T010 G3,T011 G2;G1 đã chốt đủ điều kiện quyết định cho P5.
Candidate52551/52552(start20:24:52)absent,exit0 at20:44:55 VN;control44118/44121 absent,exit0 at19:52:55.
Artifacts outputs/g1-{control,c1}-dev-b-gold-01.jsonl/.traces.jsonl/.run.json;80/80 mỗi member,actual calls190/202.
Logs outputs/logs/g1-c1-dev-b-gold-01-worker.log/supervisor.log;tail -n5 only;không job G1 còn chạy.
Candidate35 integrity checks PASS;13 source+11 model hashes/data/80 IDs pinned;evaluate từ outputs/g1-source-01 snapshot.
Live T006 source khác sau inference,giữ bất biến trong lượt T008;ASR source lock còn theo T009,không sửa src.
Summaries g1-control-dev-b-gold-summary-02.json và g1-c1-dev-b-gold-summary-01.json;old outputs giữ nguyên.
Pair G1-baseline-C1-dev-B-gold-01=1 use;historical1+pair1=dev-B2/6,validation0/2;reservation+both aggregate journal once.
Plan g1-confirmation-plan-01.json;reservation g1-reservation-01.json;control summary01/P95 correction02 giữ lịch sử.
Dev-B CI qua0,gain nhỏ hơn dev-A:possible overfit/sampling variation,chưa kết luận;failure đo được là latency.
228 full unittest/no skips,Ruff lint+format106 files PASS;evidence .codex-orchestrator/verification/T008-final-01/.
T008 commit/push receipt trong state.t008_verification và .codex-orchestrator/handoffs/T008.md;no new model/held-out use.
''' +text[end:]
text=text.replace('T008 có thể chấm G1 snapshot;hoãn đổi CLI/default/source live tới ASR exit;prepare future source edits outside live tree.','T008 đã chấm G1 snapshot,FAIL latency;CLI baseline giữ,C1 explicit fallback;source live không đổi trong ASR.')
text=text.replace('P2 frozen;T008 G1 candidate exited0/unscored,reserved2/6;T006 complete;T009 ASR launched early on free slot;no added charge.','P2 frozen;T008 G1 failed latency,both80/80 scored,journaled;dev-B2/6;T009 ASR độc quyền,không charge thêm.')
assert len(text.splitlines())<=150
q=p.with_name('.HANDOFF.T008.tmp');q.write_text(text);os.replace(q,p)
print(json.dumps({'decision':decision['decision'],'passed':False,'checks':{k:v['passed'] for k,v in checks.items()},'summary':summary_path,'dev_b_uses':2,'validation_uses':0,'handoff_lines':len(text.splitlines())}))
