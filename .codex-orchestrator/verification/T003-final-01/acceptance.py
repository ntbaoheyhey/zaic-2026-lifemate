import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0,str(Path('scripts').resolve()))
from autopilot_state import atomic_write, now, update_state
from launch_job import process_identity
from lifemate.run_io import atomic_bytes

base=Path('.codex-orchestrator/verification/T003-final-01')
read=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
state=read('outputs/autopilot-state.json')
before=read(base/'state-before.json')
report_path='research/lifemate/e3n-recheck-empty-done-dev-a-summary.json'
report=read(report_path)
protected=read(base/'protected-before.json')
complete=read(base/'completion-verification.json')
commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
remote=(base/'remote-head.log').read_text().split()[0]
assert commit==remote
assert not subprocess.check_output(['git','status','--porcelain'],text=True).strip()
assert subprocess.check_output(['git','branch','--show-current'],text=True).strip()=='codex/lifemate-autopilot'
expected=set(read(base/'precommit.json')['files'])
assert set(subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r',commit],text=True).splitlines())==expected
for p in expected:
    assert subprocess.check_output(['git','show',commit+':'+p])==Path(p).read_bytes(),p
assert read(base/'precommit.json')['passed']
assert all(sha(p)==v['sha256'] for p,v in report['artifacts'].items())
assert all(sha('src/lifemate/'+p)==v for p,v in report['provenance']['source_sha256'].items())
assert all(sha(p)==v for p,v in report['provenance']['analysis_source_sha256'].items())
assert all(sha(p)==v['sha256'] for p,v in protected.items() if p!='research/lifemate/experiments.jsonl')
journal=Path('research/lifemate/experiments.jsonl').read_bytes()
old_journal=protected['research/lifemate/experiments.jsonl']
assert hashlib.sha256(journal[:old_journal['bytes']]).hexdigest()==old_journal['sha256']
added=[json.loads(row) for row in journal[old_journal['bytes']:].splitlines()]
assert len(added)==1 and added[0]['id']=='E3n-dev-A-gold-01' and added[0]['decision']=='discard'
assert state['best']==before['best'] and state['best']['id']=='C1'
assert state['p2_v3']['frozen'] and state['p2_v3']['plateau_reached'] and state['p2_v3']['consecutive_discards']==3
assert state['dev_b_uses']==1 and state['validation_uses']==0 and state['reserved_runs']==before['reserved_runs']
assert state['p2_v3']['new_iterations']==3 and state['native_latency_followup']['started_experiments']==1
assert not state['running_jobs'] and all(process_identity(pid) is None for pid in (29817,29818))
assert read('outputs/e3n-dev-a-gold-01.run.json')['status']=='complete'
assert all(sum(1 for _ in Path(p).open())==152 for p in ['outputs/e3n-dev-a-gold-01.jsonl','outputs/e3n-dev-a-gold-01.traces.jsonl'])
assert report['paired']['bootstrap_repeats']==1000 and report['paired']['seed']==2026
assert report['decision']=='discard' and not report['gate']['passed'] and not report['gate']['checks']['gain']
assert complete['passed'] and len(complete['checks'])==31
assert len(Path('research/lifemate/HANDOFF.md').read_text().splitlines())<=150
assert 'Ran 225 tests' in (base/'unittest.log').read_text() and (base/'unittest.log').read_text().rstrip().endswith('OK')
assert 'skipped=' not in (base/'unittest.log').read_text()
assert (base/'ruff-check.log').read_text().strip()=='All checks passed!'
assert '106 files already formatted' in (base/'ruff-format.log').read_text()
at=now()
criteria=[
 {'criterion':'152/152 output with run.json provenance','status':'PASS','evidence':{'predictions':152,'traces':152,'run_json':'outputs/e3n-dev-a-gold-01.run.json','completion_checks':31,'report':str(base/'completion-verification.json'),'log':str(base/'completion-verification-02.log')}},
 {'criterion':'Summary json with delta vs best, CI95, timeouts, P95 committed','status':'PASS','evidence':{'summary':report_path,'commit':commit,'delta_points':report['paired']['delta_points'],'ci95':report['paired']['ci95'],'candidate_timeouts':5,'candidate_p95_seconds':28.0837,'bootstrap_repeats':1000,'seed':2026,'gate':'research/lifemate/e3n-dev-a-gate-01.json'}},
 {'criterion':'Journal decision + state updated','status':'PASS','evidence':{'journal':'research/lifemate/experiments.jsonl','run_id':'E3n-dev-A-gold-01','decision':'discard','new_records':1,'state':'outputs/autopilot-state.json','p2_frozen':True,'best':'C1','consecutive_discards':3,'heldout_unchanged':True}},
 {'criterion':'Tests + Ruff green, commit pushed','status':'PASS','evidence':{'tests':225,'skips':0,'ruff_lint':'PASS','ruff_format':'PASS','commit':commit,'remote_head':remote,'tests_log':str(base/'unittest.log'),'push_log':str(base/'git-push.log'),'clean_worktree':True}},
]
acceptance={'task':'T003','status':'DONE','at':at,'goal_link':'criterion 2','commit':commit,'remote_head':remote,'criteria':criteria,'precommit_checks':26,'completion_checks':31,'protected_files_unchanged':True,'source_unchanged':True,'clean_worktree':True,'heldout_uses_unchanged':True,'no_new_job_launched':True}
atomic_write(base/'acceptance.json',acceptance)
def update(old):
    old['t003_verification'].update(status='DONE',at=at,commit=commit,pushed=True,remote_head=remote,completed_at_check=152,remaining=None,acceptance=str(base/'acceptance.json'))
    old['last_checkpoint_commit']=commit
    return old
update_state('outputs/autopilot-state.json',update)
handoff=f'''# T003 — DONE
- Commit {commit}, pushed and remote verified at {at}; clean worktree.
- E3n full152/152 predictions+traces complete; run.json provenance, actual call preservation and31 integrity checks PASS.
- Original smoke10 crash PASS with0 timeout/errors; launch c0d2ed6 retained. No repeated inference/held-out use.
- Timeout-adjusted score29.9107142857 vs C1=29.0883458647; delta+0.8223684211, CI95[0,1.8421052632].
- Paired bootstrap1000 seed2026:3 higher,0 lower,149 equal;16 recheck events in16 samples.
- Timeouts5 vs9; P9528.0837s vs30.0214s. Empty7/11 and rare22.8 unchanged.
- V3 iteration gain FAIL (CI lower=0,delta<2),empty/relative latency PASS; decision DISCARD,flag OFF,C1 retained.
- Third consecutive discard L1/E2n/E3n:freeze P2/C1; skip existing T005/E9 and T007/E10 inference; existing T008 owns G1.
- Unadjusted proxy30.1738721805 is reported separately; gates/bootstrap consistently use timeout-adjusted scores.
- Summary research/lifemate/e3n-recheck-empty-done-dev-a-summary.json; v3 gate e3n-dev-a-gate-01.json; legacy gate retained.
- Journal E3n-dev-A-gold-01 appended exactly once; state/HANDOFF updated. P2 uses3/10,latency1/4,dev-B1/6,validation0/2 unchanged.
- Supervisor29817/worker29818 started18:25:39,ended19:02:33 VN,returncode0; both absent; no active model job.
- Worker log outputs/logs/e3n-dev-a-gold-01-worker.log; supervisor outputs/logs/e3n-dev-a-gold-01-supervisor.log; tail -n5 only.
- Outputs outputs/e3n-dev-a-gold-01.jsonl/.traces.jsonl/.run.json; metrics and diagnosis local; no raw data committed.
- Original inference commit3082316; all13 source files match plan/snapshot/live; outputs/e3n-source-01/lifemate preserved.
- T006 staged CPU fix may proceed after its checks; T009 ASR must recheck model slot/current provenance before launch.
- 225 full unittest PASS/no skips; Ruff lint/format PASS106 files; inference/evaluation source unchanged through commit.
- Evidence .codex-orchestrator/verification/T003-final-01/acceptance.json and acceptance.log; all4 criteria PASS.
- Repro commands: .codex-orchestrator/verification/T003-final-01/commands.txt; completion-verification-02.log and precommit.json.
- Initial local verification read nonexistent smoke key passed; corrected to saved decision/crash counters; failed log retained.
- queue.json,splits,user prompt unchanged;journal old bytes preserved;no new model/cloud job,merge,force-push or followup task.
- Gold train-proxy only; no audio/CUDA/G5 or official competition quality claim. Do not rerun discarded E3n.
'''
assert len(handoff.splitlines())<=40
atomic_bytes('.codex-orchestrator/handoffs/T003.md',handoff.encode())
result={'status':'DONE','summary':f'E3n complete152/152; discard under v3: delta+0.8224,CI95[0,1.8421],timeouts5 vs9,P9528.0837s vs30.0214s. Third consecutive discard freezes P2 on C1. Journal/state/HANDOFF updated;225 tests and Ruff pass;commit {commit[:7]} pushed and all4 criteria verified.','evidence':[str(base/'acceptance.json'),str(base/'acceptance.log'),str(base/'commands.txt'),str(base/'completion-verification.json'),report_path,'research/lifemate/e3n-dev-a-gate-01.json','research/lifemate/e3n-dev-a-legacy-gate-01.json','research/lifemate/experiments.jsonl','outputs/autopilot-state.json','outputs/e3n-dev-a-gold-01.run.json',str(base/'unittest.log'),str(base/'ruff-check.log'),str(base/'ruff-format.log'),str(base/'git-push.log'),str(base/'remote-head.log'),commit],'recheck_after_s':1800,'followups':[]}
atomic_write('.codex-orchestrator/results/T003.json',result)
print(json.dumps({'status':'DONE','commit':commit,'remote_verified':True,'criteria':[{k:c[k] for k in ['criterion','status']} for c in criteria],'result':'.codex-orchestrator/results/T003.json','handoff_lines':len(handoff.splitlines()),'tests':225,'p2_frozen':True}))
