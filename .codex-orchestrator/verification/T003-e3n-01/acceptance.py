import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0,'scripts')
from autopilot_state import atomic_write, now, update_state
from launch_job import process_identity
from lifemate.run_io import atomic_bytes

base=Path('.codex-orchestrator/verification/T003-e3n-01')
read=lambda path:json.loads(Path(path).read_text())
sha=lambda path:hashlib.sha256(Path(path).read_bytes()).hexdigest()
state=read('outputs/autopilot-state.json')
job=read(base/'full-job.json')
meta=read('outputs/e3n-dev-a-gold-01.run.json')
plan=read('research/lifemate/e3n-experiment-plan.json')
protected=read(base/'protected-before.json')
commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
remote=(base/'remote-head.log').read_text().split()[0]
assert commit==remote
assert not subprocess.check_output(['git','status','--porcelain'],text=True).strip()
assert process_identity(job['pid'])==job['identity']
assert process_identity(job['worker_pid'])==job['worker_identity']
assert len(state['running_jobs'])==1 and state['running_jobs'][0]['id']==job['id']
assert meta['status']=='running'
assert all(sha(p)==digest for p,digest in plan['source_sha256'].items())
assert state['best']['id']=='C1' and state['best']['flags']==[]
assert state['p2_v3']['new_iterations']==3 and state['p2_v3']['consecutive_discards']==2
assert state['dev_b_uses']==1 and state['validation_uses']==0
assert sha('outputs/splits.json')==protected['splits']
assert sha('.codex-orchestrator/queue.json')==protected['queue']
assert sha('research/lifemate/codex-cli-resume-prompt.md')==protected['user_prompt']
assert len(Path('research/lifemate/HANDOFF.md').read_text().splitlines())<=150
assert 'Ran 219 tests' in (base/'unittest.log').read_text() and (base/'unittest.log').read_text().rstrip().endswith('OK')
assert (base/'ruff-check.log').read_text().strip()=='All checks passed!'
assert '106 files already formatted' in (base/'ruff-format.log').read_text()
pred_count=sum(1 for _ in Path('outputs/e3n-dev-a-gold-01.jsonl').open())
trace_count=sum(1 for _ in Path('outputs/e3n-dev-a-gold-01.traces.jsonl').open())
assert 0<=pred_count<152 and abs(pred_count-trace_count)<=1
journal=[json.loads(row) for row in Path('research/lifemate/experiments.jsonl').read_text().splitlines()]
assert sum(row['id']=='E3n-smoke-01' for row in journal)==1
assert not any(row['id']=='E3n-dev-A-gold-01' for row in journal)
assert not Path('research/lifemate/e3n-recheck-empty-done-dev-a-summary.json').exists()
criteria=[
 {'criterion':'152/152 output with run.json provenance','status':'PENDING','evidence':{'predictions':pred_count,'traces':trace_count,'planned':152,'run_status':meta['status'],'run_json':'outputs/e3n-dev-a-gold-01.run.json','provenance_verified':True,'launch_report':'research/lifemate/e3n-launch-01.json'}},
 {'criterion':'Summary json with delta vs best, CI95, timeouts, P95 committed','status':'PENDING','evidence':'Full run still active; no evaluation/bootstrap/gate/summary performed or claimed.'},
 {'criterion':'Journal decision + state updated','status':'PARTIAL','evidence':'Smoke journaled exactly once; state records active full run and P2 reservation3/10. Full keep/discard journal decision waits for evaluation.'},
 {'criterion':'Tests + Ruff green, commit pushed','status':'PASS_FOR_LAUNCH_STEP','evidence':{'tests':219,'skips':0,'ruff_lint':'PASS','ruff_format':'PASS','commit':commit,'remote_head':remote,'tests_log':str(base/'unittest.log'),'push_log':str(base/'git-push.log')}},
]
acceptance={'task':'T003','status':'WAITING','at':now(),'goal_link':'criterion 2','commit':commit,'criteria':criteria,'running_job':job,'recheck_after_s':2700,'source_unchanged':True,'clean_worktree':True,'protected_files_unchanged':True,'heldout_uses_unchanged':True,'smoke_quality_claim':False}
atomic_write(base/'acceptance.json',acceptance)
def update(old):
    old['t003_verification'].update(status='WAITING',at=now(),commit=commit,pushed=True,remote_head=remote,completed_at_check=pred_count,acceptance=str(base/'acceptance.json'))
    old['progress_snapshot']={'at':now(),'jobs':[{'id':job['id'],'completed':pred_count,'total':152,'status':'running'}]}
    return old
update_state('outputs/autopilot-state.json',update)
handoff='\n'.join([
 '# T003 — WAITING',
 f'- Commit {commit}, pushed and remote verified at {now()}.',
 '- E3n only changes --recheck-empty-done on C1/native; E9/E10/ask-continues/compact remain OFF. No source edits.',
 '- Crash-only smoke10 completed:0 timeouts,0 execution/backend errors; actual trace calls match predictions. No quality claim.',
 '- Plan research/lifemate/e3n-experiment-plan.json; smoke research/lifemate/e3n-smoke-01.json; smoke journal appended once.',
 f"- Full152 detached RUNNING:supervisor {job['pid']},worker {job['worker_pid']},started {job['started']}; both identities verified.",
 f'- Progress at final check:{pred_count}/152 predictions,{trace_count}/152 traces; no evaluation/decision yet.',
 '- Worker log outputs/logs/e3n-dev-a-gold-01-worker.log; supervisor outputs/logs/e3n-dev-a-gold-01-supervisor.log; tail -n5 only.',
 '- Outputs outputs/e3n-dev-a-gold-01.jsonl + .traces.jsonl + .run.json; source snapshot outputs/e3n-source-01/lifemate.',
 '- Command, PID/start identity, and frozen provenance:research/lifemate/e3n-launch-01.json and state.running_jobs.',
 '- Recheck after2700s. Never launch duplicate run; first check stored PID+command+start and log.',
 '- Source must stay immutable while running. Resume only with identical source/model/data/config; original source commit3082316.',
 '- Full152 source/config/control ID provenance already checked; completion and152 paired actual-call records still need verification.',
 '- After completion:evaluate,diagnose_runs bootstrap1000 seed2026 vs C1,check_gates iteration v3; commands in verification directory.',
 '- Then commit aggregate summary with delta/CI95/timeouts/P95,gate,journal keep/discard decision,state,HANDOFF; test/Ruff and push.',
 '- P2 new iterations3/10 (reserved before full); latency1/4;discards2;dev-B1/6;validation0/2;bestC1 unchanged.',
 '- If E3n discarded:third consecutive discard freezes P2/C1; skip E9/E10 inference and advance existing T008 G1. No duplicate followup.',
 '- 219 unittest PASS/no skips;Ruff lint+format PASS106 files. Tested inference source unchanged through pushed commit.',
 '- Evidence .codex-orchestrator/verification/T003-e3n-01/:acceptance.json/log,commands.txt,full-job.json,run-at-launch.json,test/Ruff/git logs.',
 '- queue.json,splits,user prompt unchanged;no held-out use;no model download,cloud run,merge or force-push.',
 '- Full acceptance remains PENDING:152 completion,evaluation,summary and final decision. This is a launch checkpoint only.',
 '',
])
assert len(handoff.splitlines())<=40
atomic_bytes('.codex-orchestrator/handoffs/T003.md',handoff.encode())
result={'status':'WAITING','summary':f'E3n smoke10 passed with0 timeouts/errors. Full152 running detached (supervisor{job["pid"]}/worker{job["worker_pid"]}); {pred_count}/152 at final check. Plan/provenance/smoke journal/state/HANDOFF saved;219 tests and Ruff pass;launch commit{commit[:7]} pushed. Full evaluation,bootstrap1000,v3 gate and keep/discard remain pending.','evidence':[str(base/'acceptance.json'),str(base/'acceptance.log'),str(base/'commands.txt'),'research/lifemate/e3n-launch-01.json','research/lifemate/e3n-experiment-plan.json','research/lifemate/e3n-smoke-01.json','outputs/e3n-dev-a-gold-01.run.json','outputs/logs/e3n-dev-a-gold-01-worker.log',str(base/'unittest.log'),str(base/'ruff-check.log'),str(base/'ruff-format.log'),str(base/'git-push.log'),commit],'recheck_after_s':2700,'followups':[]}
atomic_write('.codex-orchestrator/results/T003.json',result)
print(json.dumps({'status':'WAITING','commit':commit,'remote_verified':True,'prediction_records':pred_count,'trace_records':trace_count,'planned':152,'criteria':[{'criterion':c['criterion'],'status':c['status']} for c in criteria],'result':'.codex-orchestrator/results/T003.json','recheck_after_s':2700}))
