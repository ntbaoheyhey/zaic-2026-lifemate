import ast
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0,'scripts')
from autopilot_state import atomic_write, now, update_state
from launch_job import active, process_identity
from reserve_g1_pair import command_fingerprint

V=Path('.codex-orchestrator/verification/T008-candidate-01')
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
s=load('outputs/autopilot-state.json')
plan=load('research/lifemate/g1-confirmation-plan-01.json')
before=load(V/'before.json')
report=load('research/lifemate/g1-c1-launch-01.json')
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
remote=(V/'candidate-remote.log').read_text().split()[0]
checks={}
def check(name,value):
    checks[name]=bool(value)
    assert value,name

check('branch',subprocess.check_output(['git','branch','--show-current'],text=True).strip()=='codex/lifemate-autopilot')
check('commit_pushed_remote_matches',head==remote)
check('worktree_clean',not subprocess.check_output(['git','status','--porcelain'],text=True).strip())
check('dev_b_exactly2_validation0',s['dev_b_uses']==2 and s['validation_uses']==0)
check('one_pair_charge',s['g1_pairs'][plan['pair_id']]['charged_uses']==1)
check('reservations_preserved',s['reserved_runs']==load(V/'state-before.json')['reserved_runs'])
events=[json.loads(l) for l in Path('research/lifemate/experiments.jsonl').read_text().splitlines()]
check('journal_unique_ids',len(events)==len({e['id'] for e in events}))
check('pair_and_both_members_reserved_once',all(sum(e['id']==key+'-reservation' for e in events)==1 for key in [plan['pair_id'],*[m['id'] for m in plan['members'].values()]]))
check('control_complete_once',sum(e['id']==plan['members']['control']['id'] for e in events)==1)
check('candidate_launch_once',sum(e['id']==plan['members']['candidate']['id']+'-launch-01' for e in events)==1)
check('candidate_aggregate_pending',not any(e['id']==plan['members']['candidate']['id'] for e in events))
check('old_journal_preserved',hashlib.sha256(Path('research/lifemate/experiments.jsonl').read_bytes()[:before['journal_bytes']]).hexdigest()==before['journal_sha256'])
check('split_queue_prompt_unchanged',all(sha(p)==h for p,h in before['protected'].items()))
check('source_still_frozen',all(sha(p)==h for p,h in plan['source_sha256'].items()))
check('candidate_reservation_fingerprint',command_fingerprint(plan['members']['candidate']['command'])==plan['reservation_fingerprints']['candidate'])
check('control_artifacts_unchanged',all(sha(p)==a['sha256'] for p,a in load('research/lifemate/g1-control-dev-b-gold-summary-02.json')['artifacts'].items()))
check('control_integrity28_pass',load(V/'control-integrity.json')['passed'] and len(load(V/'control-integrity.json')['checks'])==28)
check('old_pids_absent',all(process_identity(p) is None for p in [44118,44121]))
check('one_recorded_job',len(s['running_jobs'])==1)
job=s['running_jobs'][0]
check('candidate_is_active',job['id']==plan['members']['candidate']['id'] and active(job))
check('supervisor_start_command_matches',process_identity(job['pid'])==job['identity'])
check('worker_start_command_matches',process_identity(job['worker_pid'])==job['worker_identity'])
check('run_matches_launch',all(load(report['metadata'])[k]==v for k,v in report['run_provenance'].items()))
counts={suffix:sum(1 for line in Path('outputs/g1-c1-dev-b-gold-01.'+suffix).open('rb') if line.endswith(b'\n')) for suffix in ['jsonl','traces.jsonl']}
check('candidate_incomplete',max(counts.values())<80)
check('g1_still_pending',not s['g1_confirmation']['g1_passed'] and 'G1' not in s['gate_passed'])
check('all_five_dev_a_checks_pass',all(load('research/lifemate/g1-preflight-gate-01.json')['checks'].values()))
tree=ast.parse(Path('src/lifemate/cli.py').read_text())
defaults=[kw.value.value for node in ast.walk(tree) if isinstance(node,ast.Call) and any(isinstance(arg,ast.Constant) and arg.value=='--controller' for arg in node.args) for kw in node.keywords if kw.arg=='default' and isinstance(kw.value,ast.Constant)]
check('cli_default_baseline_until_g1',defaults==['baseline'])
check('full225_tests_no_skips','Ran 225 tests' in (V/'unittest.log').read_text() and (V/'unittest.log').read_text().rstrip().endswith('OK'))
check('ruff_lint_pass',(V/'ruff-check.log').read_text().strip()=='All checks passed!')
check('ruff_format_pass','106 files already formatted' in (V/'ruff-format.log').read_text())
check('handoff_bounded',len(Path('research/lifemate/HANDOFF.md').read_text().splitlines())<=150)
at=now()
criteria={
 'reservation_and_both_runs_journaled_dev_b2':{'status':'PARTIAL','evidence':'Pair and both member reservations recorded before inference; baseline completed aggregate and candidate launch recorded exactly once; dev-B exactly2. Candidate completed aggregate pending.'},
 'g1_all_v3_checks_and_decision':{'status':'PENDING','evidence':'Five dev-A preflight checks pass; candidate running. Pair comparison/bootstrap and v3/legacy decision await completion.'},
 'conditional_default_switch_and_tests':{'status':'PENDING','evidence':'CLI baseline preserved until G1 decision.225 full tests/no skips and Ruff lint/format pass on unchanged source.'},
 'commit_pushed':{'status':'PASS','commit':head,'remote_head':remote},
}
acceptance={'at':at,'task':'T008','status':'WAITING','checks':checks,'passed_integrity_checks':len(checks),'acceptance_criteria':criteria,'job':job,'counts':counts,'control_samples':80,'dev_b_uses':2,'validation_uses':0,'recheck_after_s':1800,'source_unchanged_since_test_run':True}
atomic_write(V/'acceptance.json',acceptance)
def patch(s):
    s['t008_verification'].update(at=at,status='WAITING',commit=head,remote_head=remote,acceptance=str(V/'acceptance.json'),counts_at_verification=counts,recheck_after_s=1800)
    return s
update_state('outputs/autopilot-state.json',patch)
handoff=f'''# T008 — WAITING
- Control completion commit e03ce0565d3f306ee4bbeae767753093c7983d18 and candidate launch commit {head}, pushed; remote verified.
- G1 pair G1-baseline-C1-dev-B-gold-01 still costs exactly one use; historical1+pair1=dev-B2/6; validation0/2.
- Baseline COMPLETE80/80, exit0; supervisor44118/worker44121 absent;28 integrity checks PASS;190 actual calls preserved.
- Baseline score24.518939/100,2 timeouts,0 execution errors; gate-standard nearest-rank P9527.8943s.
- Summary research/lifemate/g1-control-dev-b-gold-summary-02.json; original01 preserved (linear P9527.89681s); correction journaled, no rerun/use.
- Baseline completed aggregate appended exactly once; pair/member reservations and both member launches journaled.
- C1 RUNNING supervisor{job['pid']}/worker{job['worker_pid']},started{job['started']}; exact PID/command/start verified.
- Counts at {at}: {counts['jsonl']}/80 predictions,{counts['traces.jsonl']}/80 traces; no partial quality scoring.
- Worker log outputs/logs/g1-c1-dev-b-gold-01-worker.log; supervisor same prefix-supervisor.log; inspect tail -n5 only.
- Artifacts outputs/g1-c1-dev-b-gold-01.jsonl/.traces.jsonl/.run.json; --resume; source commit e03ce05 clean at launch.
- Plan research/lifemate/g1-confirmation-plan-01.json;13 source/11 model hashes,data+80 IDs pinned; all flags OFF.
- Candidate launch research/lifemate/g1-c1-launch-01.json; differs from baseline only controller/output; reserved fingerprint exact.
- Keep src/lifemate immutable until candidate completes; T006 stage outside; other model jobs must wait.
- Recheck after1800s: verify current PID/start/command and bounded log/counts first. Never launch a second model job while active.
- On completion verify80 paired records/provenance/actual calls; evaluate saved candidate artifacts with traces once.
- Diagnose baseline+C1 timeout-adjusted scores,bootstrap1000 seed2026; retain v3+legacy G1; journal candidate aggregate once.
- Never rerun completed member/config or reserve another use. Baseline metrics already exist; reuse without overwriting.
- G1 PENDING,5 dev-A checks PASS; CLI baseline remains; conditional winner default switch+regression tests/full suite/Ruff pending.
- 225 full unittest/no skips,Ruff lint+format106 files PASS before commit; source unchanged throughout candidate launch.
- Evidence .codex-orchestrator/verification/T008-candidate-01/acceptance.json and acceptance.log; {len(checks)} checks PASS.
- Commands/logs: control-integrity.log,evaluate-control.log,unittest.log,ruff-check.log,ruff-format.log,detach-candidate.log,candidate-push.log,candidate-remote.log.
- Result .codex-orchestrator/results/T008.json WAITING; goal criterion3 incomplete only because candidate is running; no followups.
- splits,orchestrator queue,user prompt unchanged;historical journal/artifacts preserved;no source change/new model/cloud job.
'''
assert len(handoff.splitlines())<=40
p=Path('.codex-orchestrator/handoffs/T008.md')
oldpath=V/'orchestrator-handoff-before.md'
assert not oldpath.exists();oldpath.write_text(p.read_text())
tmp=p.with_name('.T008.tmp');tmp.write_text(handoff);os.replace(tmp,p)
result_path=Path('.codex-orchestrator/results/T008.json')
if result_path.exists():
    atomic_write(V/'result-before.json',load(result_path))
atomic_write(result_path,{'status':'WAITING','summary':f'G1 baseline complete and journaled80/80:24.518939 gold proxy,2 timeouts. Reserved C1 candidate running detached {job["pid"]}/{job["worker_pid"]}, {counts["jsonl"]}/80; dev-B exactly2/6. G1 decision and conditional default switch await candidate completion.225 tests and Ruff pass; commits e03ce05 and {head[:7]} pushed.','evidence':[str(V/'acceptance.json'),str(V/'acceptance.log'),'research/lifemate/g1-control-dev-b-gold-summary-02.json','research/lifemate/g1-c1-launch-01.json',str(V/'unittest.log'),str(V/'ruff-check.log'),str(V/'ruff-format.log'),str(V/'candidate-push.log'),str(V/'candidate-remote.log'),head],'recheck_after_s':1800,'followups':[]})
print(json.dumps({'status':'WAITING','integrity_checks_passed':len(checks),'acceptance':{k:v['status'] for k,v in criteria.items()},'counts':counts,'dev_b_uses':2,'commit':head,'remote_matches':head==remote,'result':str(result_path)}))
