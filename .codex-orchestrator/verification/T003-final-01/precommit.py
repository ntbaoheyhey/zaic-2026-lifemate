import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path('scripts').resolve()))
from autopilot_state import atomic_write, now

base=Path('.codex-orchestrator/verification/T003-final-01')
read=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
checks={}
def check(name,value):
    checks[name]=bool(value)
    assert value,name

state=read('outputs/autopilot-state.json')
before=read(base/'state-before.json')
plan=read('research/lifemate/e3n-experiment-plan.json')
report=read('research/lifemate/e3n-recheck-empty-done-dev-a-summary.json')
protected=read(base/'protected-before.json')
summary='research/lifemate/e3n-recheck-empty-done-dev-a-summary.json'
check('correct_branch',subprocess.check_output(['git','branch','--show-current'],text=True).strip()=='codex/lifemate-autopilot')
check('protected_files_unchanged',all(sha(p)==v['sha256'] for p,v in protected.items() if p!='research/lifemate/experiments.jsonl'))
journal_bytes=Path('research/lifemate/experiments.jsonl').read_bytes()
old_journal=protected['research/lifemate/experiments.jsonl']
check('journal_old_bytes_preserved',hashlib.sha256(journal_bytes[:old_journal['bytes']]).hexdigest()==old_journal['sha256'])
added=[json.loads(row) for row in journal_bytes[old_journal['bytes']:].splitlines()]
check('exactly_one_new_journal_record',len(added)==1 and added[0]['id']=='E3n-dev-A-gold-01' and added[0]['decision']=='discard')
rows=[json.loads(row) for row in journal_bytes.splitlines()]
check('no_duplicate_full_or_smoke',all(sum(r['id']==run for r in rows)==1 for run in ['E3n-smoke-01','E3n-dev-A-gold-01']))
check('inference_source_unchanged',all(sha(p)==h for p,h in plan['source_sha256'].items()))
check('analysis_source_unchanged',all(sha(p)==h for p,h in report['provenance']['analysis_source_sha256'].items()))
check('all_recorded_artifact_hashes_match',all(sha(p)==v['sha256'] for p,v in report['artifacts'].items()))
check('152_complete_with_provenance',report['completion']['samples']==report['completion']['paired_traces']==152 and read('outputs/e3n-dev-a-gold-01.run.json')['status']=='complete' and read(base/'completion-verification.json')['passed'])
check('paired_bootstrap1000',report['paired']['samples']==152 and report['paired']['bootstrap_repeats']==1000 and report['paired']['seed']==2026)
check('decision_matches_v3_gate',report['decision']=='discard' and not report['gate']['passed'] and not report['gate']['checks']['gain'] and report['gate']['rule_version']=='v3')
check('score_delta_ci_present',report['paired']['delta_points']==report['gate']['delta_points'] and report['paired']['ci95']==report['gate']['ci95'] and abs(report['candidate']['score']-report['control']['score']-report['paired']['delta_points'])<1e-12)
check('timing_present',all(isinstance(report[arm][field],(int,float)) for arm in ['control','candidate'] for field in ['timeouts','p95_seconds']))
check('state_result_matches_summary',all(state['p2_results']['E3n'][k]==v for k,v in {'score':report['candidate']['score'],'delta_points':report['paired']['delta_points'],'ci95':report['paired']['ci95'],'summary':summary,'kept':False}.items()))
check('best_unchanged',state['best']==before['best'])
check('p2_frozen_at_plateau',state['p2_v3']['consecutive_discards']==3 and state['p2_v3']['plateau_reached'] and state['p2_v3']['frozen'] and state['p2_v3']['frozen_best']=='C1')
check('no_additional_budget_or_reservation',state['reserved_runs']==before['reserved_runs'] and state['dev_b_uses']==before['dev_b_uses']==1 and state['validation_uses']==before['validation_uses']==0 and state['p2_v3']['new_iterations']==before['p2_v3']['new_iterations']==3 and state['native_latency_followup']['started_experiments']==before['native_latency_followup']['started_experiments']==1)
check('no_gate_falsely_passed',state['gate_passed']==before['gate_passed']==['G0'])
check('job_finished_no_new_job',not state['running_jobs'] and state['last_job']==before['last_job'] and state['pending_experiment']['status']=='complete')
check('handoff_under150_lines',len(Path('research/lifemate/HANDOFF.md').read_text().splitlines())<=150)
check('tests225_pass_no_skip','Ran 225 tests' in (base/'unittest.log').read_text() and (base/'unittest.log').read_text().rstrip().endswith('OK') and 'skipped=' not in (base/'unittest.log').read_text())
check('ruff_lint_pass',(base/'ruff-check.log').read_text().strip()=='All checks passed!')
check('ruff_format_pass','106 files already formatted' in (base/'ruff-format.log').read_text())
check('diff_check_pass',subprocess.run(['git','diff','--check'],capture_output=True).returncode==0)
expected={'research/lifemate/HANDOFF.md','research/lifemate/experiments.jsonl','research/lifemate/e3n-dev-a-gate-01.json','research/lifemate/e3n-dev-a-legacy-gate-01.json',summary}
changed={line[3:] for line in subprocess.check_output(['git','status','--porcelain'],text=True).splitlines()}
check('only_five_aggregate_files_changed',changed==expected)
staged=subprocess.check_output(['git','diff','--cached','--name-only'],text=True).splitlines()
check('only_expected_files_staged',set(staged)<=expected)
atomic_write(base/'precommit.json',{'at':now(),'passed':all(checks.values()),'checks':checks,'files':sorted(expected)})
print(json.dumps({'passed':all(checks.values()),'checks':len(checks),'aggregate_files':len(expected),'tests':225,'p2_frozen':True,'heldout_unchanged':True}))
