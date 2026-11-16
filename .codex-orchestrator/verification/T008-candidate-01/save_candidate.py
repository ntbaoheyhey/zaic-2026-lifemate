import hashlib
import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import append_experiment, atomic_write, now, update_state
from launch_job import active, process_identity
from reserve_g1_pair import command_fingerprint

V=Path('.codex-orchestrator/verification/T008-candidate-01')
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
s=load('outputs/autopilot-state.json')
plan=load('research/lifemate/g1-confirmation-plan-01.json')
before=load(V/'before.json')
run_path='outputs/g1-c1-dev-b-gold-01.run.json'
run=load(run_path)
assert len(s['running_jobs'])==1
job=s['running_jobs'][0]
assert job['id']==plan['members']['candidate']['id'] and active(job)
assert process_identity(job['pid'])==job['identity'] and process_identity(job['worker_pid'])==job['worker_identity']
assert s['dev_b_uses']==2 and s['validation_uses']==0
assert run['samples']==80 and run['status']=='running' and not run['working_tree_dirty']
assert run['commit']==(V/'control-remote.log').read_text().split()[0]
assert run['config']['controller']=='native' and run['config']['partition']=='dev-B'
assert run['mode']=='gold-transcript-train-diagnostic'
assert run['source_sha256']=={Path(p).name:h for p,h in plan['source_sha256'].items()}
assert all(sha(p)==h for p,h in plan['source_sha256'].items())
assert all(sha(p)==h for p,h in before['protected'].items())
for k in ['ask_continues','recheck_empty_done','compact_tool_spec','normalize_arguments','ask_policy_fix','no_prefix_cache']:
    assert run['config'][k] is False
control=load('outputs/g1-control-dev-b-gold-01.run.json')
for k in ['source_sha256','models','dataset_sha256','selection_sha256','manifest_sha256','transcripts_sha256','mode','samples']:
    assert run[k]==control[k],k
assert {k for k in run['config'] if run['config'][k]!=control['config'][k]}=={'controller','output'}
assert job['cmd']==plan['members']['candidate']['command'] and '--resume' in job['cmd']
assert command_fingerprint(job['cmd'])==s['reserved_runs'][job['id']]['fingerprint']==plan['reservation_fingerprints']['candidate']
assert hashlib.sha256(Path('research/lifemate/experiments.jsonl').read_bytes()[:before['journal_bytes']]).hexdigest()==before['journal_sha256']
assert not Path('.codex-orchestrator/STOP').exists() and not s['user_paused']
counts={suffix:sum(1 for _ in Path('outputs/g1-c1-dev-b-gold-01.'+suffix).open()) if Path('outputs/g1-c1-dev-b-gold-01.'+suffix).exists() else 0 for suffix in ['jsonl','traces.jsonl']}
assert max(counts.values())<80
at=now()

# Preserve the original report; align the derived P95 with diagnose_runs.py's
# pre-existing nearest-rank definition, which is authoritative for the gate.
old_summary='research/lifemate/g1-control-dev-b-gold-summary-01.json'
summary=load(old_summary)
summary_path='research/lifemate/g1-control-dev-b-gold-summary-02.json'
assert not Path(summary_path).exists()
times=sorted(d['elapsed_seconds'] for d in load('outputs/g1-control-dev-b-gold-01.metrics.json')['details'])
summary['timing']['p95_seconds']=times[math.ceil(len(times)*.95)-1]
summary['timing']['p95_definition']='nearest-rank, identical to scripts/diagnose_runs.py trace_stats'
summary.update(at=at,supersedes=old_summary,correction='Original P95 used linear interpolation (27.896810s); gate-standard nearest rank is27.894300s. Existing metrics reused; no inference, replay, model evaluation or budget change.',candidate_status='running')
atomic_write(summary_path,summary)
append_experiment('research/lifemate/experiments.jsonl',{'id':'G1-control-P95-definition-01','run_id':plan['members']['control']['id'],'at':at,'partition':'dev-B','commit':run['commit'],'decision':'aggregate-timing-definition-corrected','reason':summary['correction'],'summary':summary_path,'timing':summary['timing'],'new_heldout_uses':0,'dev_b_uses':2,'validation_uses':0})

report_path='research/lifemate/g1-c1-launch-01.json'
assert not Path(report_path).exists()
report={'task':'T008','at':at,'status':'WAITING','pair_id':plan['pair_id'],'pair_role':'candidate','job':job,'supervisor_log':'outputs/logs/g1-c1-dev-b-gold-01-supervisor.log','metadata':run_path,'run_provenance':{k:run[k] for k in ['config','commit','working_tree_dirty','source_sha256','models','dataset_sha256','selection_sha256','manifest_sha256','mode','samples','created_at']},'progress_counts':counts,'quality_evaluated':False,'g1_passed':False,'control_summary':summary_path,'plan':'research/lifemate/g1-confirmation-plan-01.json','budget':{'dev_b_uses':2,'validation_uses':0,'additional_charge_on_launch':0},'verified':{'pid_command_start_identity':True,'one_model_job':True,'source_matches_plan':True,'same80_ids_data_models_as_control':True,'one_factor_controller_only':True,'reservation_fingerprint_matches':True,'split_queue_prompt_unchanged':True,'historical_journal_preserved':True,'all_flags_off':True,'clean_source_at_launch':True,'cli_default_still_baseline':True},'tests':{'unittest':225,'skips':0,'ruff':'PASS','format':'PASS','source_unchanged_since_tests':True},'evidence':str(V),'recheck_after_s':1800,'next_action':'Verify candidate PID/start/command; while active WAITING. When complete verify80 paired records/provenance/actual calls, evaluate saved outputs, diagnose baseline/C1 bootstrap1000 seed2026, record v3 and legacy G1, append candidate aggregate once, conditionally switch defaults with tests. Never rerun either completed member; dev-B stays2. Source frozen until candidate completes.'}
atomic_write(report_path,report)
append_experiment('research/lifemate/experiments.jsonl',{'id':job['id']+'-launch-01','run_id':job['id'],'pair_id':plan['pair_id'],'pair_role':'candidate','at':at,'partition':'dev-B','commit':run['commit'],'decision':'detached-started-not-evaluated','reason':'Control complete and journaled; candidate launched once with exact reserved command/source and --resume. Model slot and PID/start/command verified; no new budget charge. Completion, quality comparison and G1 remain pending.','report':report_path,'samples_planned':80,'heldout_uses_added':0,'dev_b_uses':2,'validation_uses':0})
def patch(s):
    assert s['running_jobs'][0]['worker_pid']==job['worker_pid']
    s['g1_confirmation'].update(status='control-complete-candidate-running',candidate_launch_report=report_path,recheck_after_s=1800)
    s['g1_confirmation']['members']['control'].update(summary=summary_path,timing=summary['timing'])
    s['g1_confirmation']['members']['candidate'].update(status='running',job=job,run_metadata=run_path,source_commit=run['commit'])
    s['g1_pair_reservation']['status']='control-complete-candidate-running'
    for q in s['queue']:
        if q['id']==job['id']: q.update(status='running',started=job['started'],job_report=report_path)
        elif q['id']==plan['members']['control']['id']: q['summary']=summary_path
        elif q['id']=='P4-train-ASR-01': q.update(slot_release_note='G1 candidate supervisor52551/worker52552 started20:24:52 VN holds the single model slot; recheck current PID/identity/start before any ASR launch.')
    s['next_step']='T008 WAITING: G1 baseline complete/scored/journaled; reserved C1 candidate running detached. Recheck PID/start/command and80 paired outputs, then evaluate pair and decide G1; conditional default switch with tests. Never rerun completed members; dev-B2/6. Keep src/lifemate frozen until candidate complete; other model work waits.'
    s['completed_steps'].append('T008-G1-candidate-detached-launch-01')
    s['progress_snapshot']={'at':at,'jobs':[{'id':job['id'],'completed':counts['jsonl'],'total':80,'status':'running'}],'last_completed':{'id':plan['members']['control']['id'],'completed':80,'total':80,'status':'complete-evaluated'}}
    s['t008_verification'].update(at=at,status='WAITING',acceptance=str(V/'acceptance.json'),control_summary=summary_path,candidate_launch_report=report_path,counts_at_verification=counts,recheck_after_s=1800,control_result_commit=run['commit'])
    return s
update_state('outputs/autopilot-state.json',patch)
p=Path('research/lifemate/HANDOFF.md')
text=p.read_text();lines=text.splitlines();lines[0]=f'# HANDOFF — cập nhật {at}, RUNNING';text='\n'.join(lines)+'\n'
start=text.index('## Job model và xác nhận G1\n');end=text.index('## Bước vừa xong\n')
text=text[:start]+f'''## Job model và xác nhận G1
T008 C1 RUNNING:supervisor{job['pid']}/worker{job['worker_pid']},start{job['started']};exact PID+command+start verified.
Worker outputs/logs/g1-c1-dev-b-gold-01-worker.log;supervisor same prefix-supervisor.log;tail -n5 only.
Candidate outputs/g1-c1-dev-b-gold-01.jsonl/.traces.jsonl/.run.json;counts{counts['jsonl']}/80 predictions,{counts['traces.jsonl']}/80 traces;not evaluated.
Control44118/44121 absent,exit0,end19:52:55 VN;80/80 complete;28 integrity checks PASS;actual190 calls preserved.
Control score24.518939/100,timeouts2,nearest-rank P9527.8943s;summary g1-control-dev-b-gold-summary-02.json.
Original summary01 preserved;P95 interpolation27.89681 corrected to gate-standard nearest rank;no rerun/use.
Control aggregate journaled once;summary02 correction separate;candidate launch journaled,completed aggregate pending.
Pair G1-baseline-C1-dev-B-gold-01 baseline+C1,same80 dev-B gold=1 use;historical1+pair1=dev-B2/6,validation0/2.
Plan g1-confirmation-plan-01.json;reservation g1-reservation-01.json;candidate launch g1-c1-launch-01.json.
Candidate source commit{run['commit'][:7]},clean at launch;13 source hashes match baseline;11 model hashes/data/IDs pinned;--resume.
KHÓA src/lifemate through candidate completion;outputs/g1-source-01/lifemate snapshot;T006 stage externally.
G1-preflight5 dev-A checks PASS;G1 PENDING,CLI baseline retained;candidate comparison/default switch remains.
225 full unittest/no skips,Ruff106 files PASS;evidence .codex-orchestrator/verification/T008-candidate-01/;recheck1800s.
Control completion commit{run['commit'][:7]} pushed;candidate launch commit/push receipt state.t008_verification/T008 handoff.
Next T008 verify candidate identity/completion,score once,bootstrap1000 seed2026,v3+legacy G1,conditional tested defaults;never rerun either config.
''' + text[end:]
text=text.replace('Native rare22.8 so27.0 trên25 mẫu;G1 pair reserve2/6,baseline80/80,candidate pending;eligibility không phải G1 pass.','Native rare22.8 so27.0 trên25 mẫu;G1 pair2/6,baseline scored80/80,candidate running;eligibility không phải G1 pass.')
text=text.replace('P2 freeze sớm;T008 control complete+scored,candidate queued,reserved2/6;launch candidate on pinned source,không charge thêm.','P2 frozen;T008 control complete+scored,C1 candidate running,reserved2/6;other model jobs wait;no additional charge.')
assert len(text.splitlines())<=150
tmp=p.with_name('.HANDOFF.T008.tmp');tmp.write_text(text);os.replace(tmp,p)
print(json.dumps({'status':'WAITING','pid':job['pid'],'worker_pid':job['worker_pid'],'started':job['started'],'counts':counts,'dev_b_uses':2,'report':report_path,'handoff_lines':len(text.splitlines())}))
