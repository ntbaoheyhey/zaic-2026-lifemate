import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import append_experiment, atomic_write, now, update_state
from launch_job import active, process_identity
from reserve_g1_pair import command_fingerprint

V = Path('.codex-orchestrator/verification/T008-launch-01')
plan = json.loads(Path('research/lifemate/g1-confirmation-plan-01.json').read_text())
before = json.loads((V / 'before.json').read_text())
state = json.loads(Path('outputs/autopilot-state.json').read_text())
assert len(state['running_jobs']) == 1
job = state['running_jobs'][0]
assert job['id'] == plan['members']['control']['id'] and active(job)
assert job['identity'] == process_identity(job['pid'])
assert job['worker_identity'] == process_identity(job['worker_pid'])
assert state['dev_b_uses'] == 2 and state['validation_uses'] == 0
assert not Path('.codex-orchestrator/STOP').exists()
run_path = Path('outputs/g1-control-dev-b-gold-01.run.json')
run = json.loads(run_path.read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
source = {p.name: sha(p) for p in sorted(Path('src/lifemate').glob('*.py'))}
assert run['source_sha256'] == source == {Path(k).name:v for k,v in plan['source_sha256'].items()}
assert run['samples'] == 80 and run['config']['controller'] == 'baseline'
assert run['selection_sha256'] == plan['data_sha256']['ordered_selection']
assert run['dataset_sha256'] == plan['data_sha256']['dataset']
assert run['manifest_sha256'] == plan['data_sha256']['manifest']
assert run['mode'] == 'gold-transcript-train-diagnostic'
assert not run['working_tree_dirty']
assert run['config']['partition'] == 'dev-B'
for key in ['ask_continues','recheck_empty_done','compact_tool_spec','normalize_arguments','ask_policy_fix','no_prefix_cache']:
    assert run['config'][key] is False
for role, member in plan['members'].items():
    assert command_fingerprint(member['command']) == plan['reservation_fingerprints'][role]
assert not Path('outputs/g1-c1-dev-b-gold-01.run.json').exists()
assert not Path('outputs/g1-c1-dev-b-gold-01.jsonl').exists()
for name, expected in before['protected_hashes'].items():
    assert sha(name) == expected
journal = Path('research/lifemate/experiments.jsonl')
assert hashlib.sha256(journal.read_bytes()[:before['journal_bytes']]).hexdigest() == before['journal_sha256']
counts = {}
for suffix in ['jsonl','traces.jsonl']:
    p = Path('outputs/g1-control-dev-b-gold-01.' + suffix)
    counts[suffix] = sum(1 for line in p.open('rb') if line.endswith(b'\n'))
assert max(counts.values()) < 80
tests = (V / 'unittest.log').read_text()
assert 'Ran 225 tests' in tests and '\nOK\n' in tests
assert 'All checks passed!' in (V / 'ruff-check.log').read_text()
assert '106 files already formatted' in (V / 'ruff-format.log').read_text()
stamp = now()
report = {
    'task':'T008','at':stamp,'status':'WAITING','pair_id':plan['pair_id'],
    'plan':'research/lifemate/g1-confirmation-plan-01.json',
    'reservation_report':'research/lifemate/g1-reservation-01.json',
    'reservation_commit':run['commit'],'job':job,
    'supervisor_log':'outputs/logs/g1-control-dev-b-gold-01-supervisor.log',
    'metadata':str(run_path),'run_provenance':{k:run[k] for k in ['config','commit','working_tree_dirty','source_sha256','models','dataset_sha256','selection_sha256','manifest_sha256','mode','samples','created_at']},
    'progress_counts':counts,'quality_evaluated':False,'g1_passed':False,
    'candidate_status':'reserved-not-started; resume T008 after control completes',
    'budget':{'dev_b_uses':2,'validation_uses':0,'additional_charge_on_launch':0},
    'verified':{'pid_command_start_identity':True,'one_model_job':True,'source_matches_plan':True,'run_metadata_matches_plan':True,'historical_journal_preserved':True,'split_queue_prompt_unchanged':True,'candidate_not_started':True,'all_experimental_flags_off':True,'cli_default_still_baseline':True},
    'tests':{'unittest':225,'skips':0,'ruff':'PASS','format':'PASS'},
    'source_lock':'Do not edit src/lifemate until BOTH reserved G1 members finish. Both command fingerprints include live source. CPU changes must be staged elsewhere.',
    'acceptance_status':{'reservation_and_both_completed_runs_journaled':'PARTIAL: reservation and member reservation events done; completed-run aggregates pending','g1_all_v3_checks_and_decision':'PENDING: 5/5 dev-A checks pass; dev-B inference unfinished','default_switch_if_passed_and_checks':'PENDING G1; CLI baseline retained; full225 tests and Ruff green','commit_pushed':'reservation bf4b9bf pushed and remote verified; launch receipt commit follows'},
    'recheck_after_s':1200,
    'next_action':'Verify PID+command+start first. On control completion verify80 paired records/provenance and append aggregate run result; launch the pre-reserved native candidate once on exact command/source; never rerun a completed member. Then evaluate/diagnose both, v3+legacy G1, update defaults only per decision with tests.',
}
report_path = Path('research/lifemate/g1-control-launch-01.json')
assert not report_path.exists()
atomic_write(report_path, report)
append_experiment(journal, {'id':job['id']+'-launch-01','run_id':job['id'],'pair_id':plan['pair_id'],'pair_role':'control','at':stamp,'partition':'dev-B','commit':run['commit'],'decision':'detached-started-not-evaluated','reason':'Baseline member launched with exact reserved command/source and --resume after pair+member reservations were journaled; candidate remains queued. Full completion/evaluation pending; no quality claim.','report':str(report_path),'samples_planned':80,'heldout_uses_added':0,'dev_b_uses':2,'validation_uses':0})

def patch(s):
    assert s['running_jobs'][0]['worker_pid'] == job['worker_pid']
    s['g1_confirmation'].update(status='control-running', launch_report=str(report_path), source_commit=run['commit'], recheck_after_s=1200)
    s['g1_confirmation']['members']['control'].update(status='running',job=job,run_metadata=str(run_path))
    s['g1_pair_reservation']['status'] = 'control-running-candidate-reserved'
    for q in s['queue']:
        if q['id'] == job['id']:
            q['status']='running'
    s['next_step']='T008 WAITING: G1 control running detached, candidate already reserved. Recheck PID/command/start then finish baseline, launch reserved C1 sequentially on exact plan without another charge; evaluate pair and decide G1. Source frozen through BOTH members; no T006 source integration meanwhile. Other model work waits for slot.'
    s['completed_steps'].append('T008-G1-control-detached-launch-01')
    return s
update_state('outputs/autopilot-state.json',patch)

p=Path('research/lifemate/HANDOFF.md')
text=p.read_text()
lines=text.splitlines(); lines[0]=f'# HANDOFF — cập nhật {stamp}, RUNNING'
text='\n'.join(lines)+'\n'
start,end=text.index('## Job đang chạy\n'),text.index('## Bước vừa xong\n')
text=text[:start]+f'''## Job đang chạy
T008 G1 baseline RUNNING:supervisor{job['pid']}/worker{job['worker_pid']},start{job['started']};PID+command+start match.
Pair G1-baseline-C1-dev-B-gold-01 đã reserve baseline+C1,cùng80 dev-B gold=1 use;dev-B2/6,validation0/2.
Worker outputs/logs/g1-control-dev-b-gold-01-worker.log;supervisor cùng prefix-supervisor.log;tail -n5 only.
Output outputs/g1-control-dev-b-gold-01.jsonl/.traces.jsonl/.run.json;current counts{counts['jsonl']}/{80},chưa chấm.
Plan research/lifemate/g1-confirmation-plan-01.json;reservation g1-reservation-01.json;launch g1-control-launch-01.json.
Inference source commit{run['commit'][:7]},clean lúc launch;13 source/11 model hashes/data/80 IDs pinned;--resume.
KHÓA src/lifemate qua CẢ HAI member vì reservation gồm live source;outputs/g1-source-01/lifemate snapshot;T006 stage ngoài.
Candidate G1-C1-dev-B-gold-01 reserved-not-started;T008 resumed sau control complete;không scheduler/không charge thêm.
Reservation+2 member events và control launch journaled;completed-run aggregate từng member còn pending;không rerun completed config.
G1-preflight-gate-01.json:5 dev-A checks PASS;G1 PENDING;CLI baseline;không claim chất lượng từ partial/tests.
225 unittest/no skips,Ruff106 files PASS;evidence .codex-orchestrator/verification/T008-launch-01/;recheck1200s.
Reservation commitbf4b9bf pushed;launch commit/push receipt state.t008_verification và T008 handoff.
E3n29817/29818 absent;outputs/source/logs cũ giữ nguyên;không relaunch E3n/E2n;one model slot occupied.
''' + text[end:]
text=text.replace('T009 chưa launch;T008 sở hữu slot G1 tiếp theo;phải kiểm PID/provenance hiện tại,không dùng preflight13:40 mù.', 'T009 chưa launch;T008 G1 đang chiếm slot;phải kiểm PID/provenance hiện tại,không dùng preflight13:40 mù.')
text=text.replace('P2 freeze sớm;T008 G1 baseline+C1 pair đã reserve/journal,use2/6;launch control rồi candidate tuần tự,không charge thêm.', 'P2 freeze sớm;T008 control đang chạy,candidate queued,reserved2/6;T008 resumed chấm+launch candidate khi slot trống,không charge thêm.')
assert len(text.splitlines()) <=150
tmp=p.with_name('.HANDOFF.T008.tmp'); tmp.write_text(text); os.replace(tmp,p)
atomic_write(V/'launch-integrity.json',{'at':stamp,'verified':report['verified'],'counts':counts,'dev_b_uses':2,'validation_uses':0,'job_active':active(job),'handoff_lines':len(text.splitlines())})
print(json.dumps({'status':'WAITING','pid':job['pid'],'worker_pid':job['worker_pid'],'counts':counts,'verified_checks':len(report['verified']),'dev_b_uses':2,'report':str(report_path)}))
