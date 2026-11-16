import ast
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now, update_state
from check_gates import assess, legacy_assess
from launch_job import process_identity

V=Path('.codex-orchestrator/verification/T008-final-01')
load=lambda p:json.loads(Path(p).read_text())
def sha(p):
    with Path(p).open('rb') as h:
        return hashlib.file_digest(h,'sha256').hexdigest()
checks={}
def check(name,condition):
    checks[name]=bool(condition)
    assert condition,name
post='--postpush' in sys.argv
s=load('outputs/autopilot-state.json');before=load(V/'before.json')
plan=load('research/lifemate/g1-confirmation-plan-01.json')
d=load('research/lifemate/g1-decision-01.json')
pair=load('outputs/g1-baseline-vs-c1-dev-b-01.json')
a=load(plan['dev_a_report'])
summary=load('research/lifemate/g1-c1-dev-b-gold-summary-01.json')
control=load('research/lifemate/g1-control-dev-b-gold-summary-02.json')
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
check('correct_branch',subprocess.check_output(['git','branch','--show-current'],text=True).strip()=='codex/lifemate-autopilot')
check('budgets_exactly_two_zero',s['dev_b_uses']==2 and s['validation_uses']==0)
check('single_pair_charge',s['g1_pairs'][plan['pair_id']]['charged_uses']==1)
check('reservations_unchanged',s['reserved_runs']==load(V/'state-before.json')['reserved_runs'])
events=[json.loads(l) for l in Path('research/lifemate/experiments.jsonl').read_text().splitlines()]
for role,m in plan['members'].items():
    check(role+'_reservation_journaled_once',sum(e['id']==m['id']+'-reservation' for e in events)==1)
    check(role+'_launch_journaled_once',sum(e['id']==m['id']+'-launch-01' for e in events)==1)
    check(role+'_completed_aggregate_once',sum(e['id']==m['id'] for e in events)==1)
    meta=load(s['g1_confirmation']['members'][role]['run_metadata'])
    check(role+'_reserved_before_start',datetime.fromisoformat(s['reserved_runs'][m['id']]['reserved_at'])<datetime.fromisoformat(meta['created_at']))
    check(role+'_80_complete',meta['samples']==80 and meta['status']=='complete' and s['g1_confirmation']['members'][role]['status']=='complete-evaluated')
check('pair_reservation_journaled_once',sum(e['id']==plan['pair_id']+'-reservation' for e in events)==1)
check('pair_decision_journaled_once',sum(e['id']==plan['pair_id']+'-decision-01' for e in events)==1)
check('historical_journal_preserved',hashlib.sha256(Path('research/lifemate/experiments.jsonl').read_bytes()[:before['journal_bytes']]).hexdigest()==before['journal_sha256'])
check('protected_files_unchanged',all(sha(p)==h for p,h in before['protected'].items()))
check('live_source_unchanged',all(sha(p)==h for p,h in before['source_live'].items()))
check('asr_pinned_source_unchanged',all(sha(p)==h for p,h in load('.codex-orchestrator/verification/T009-launch-01/provenance.json')['source_sha256'].items()))
check('g1_snapshot_unchanged',all(sha(Path(plan['source_snapshot'])/Path(p).name)==h for p,h in plan['source_sha256'].items()))
check('both_run_artifacts_unchanged',all(sha(p)==x['sha256'] for r in [control,summary] for p,x in r['artifacts'].items()))
check('all_raw_artifacts_ignored',all(subprocess.run(['git','check-ignore','-q',p]).returncode==0 for r in [control,summary] for p in r['artifacts']))
check('candidate_integrity35_pass',load(V/'candidate-integrity.json')['passed'] and len(load(V/'candidate-integrity.json')['checks'])==35)
check('paired80_bootstrap1000_seed2026',pair['paired']['samples']==80 and pair['paired']['bootstrap_repeats']==1000 and pair['paired']['seed']==2026)
check('v3_gate_reproducible',assess(a,'G1',plan['noop_score'],confirmation=pair)==load('research/lifemate/g1-v3-gate-01.json'))
check('legacy_gate_retained',legacy_assess(a,'G1',plan['noop_score'],confirmation=pair)==load('research/lifemate/g1-legacy-gate-01.json'))
check('all_v3_criteria_documented',len(d['checks'])==8 and [k for k,v in d['checks'].items() if not v['passed']]==['dev_b_timeouts_not_increased','dev_b_p95_at_most_control_plus_one_second'])
check('failure_consistent_in_state',not d['passed'] and not s['best']['g1_passed'] and s['best']['g1_decided'] and s['g1_confirmation']['status']=='decided-failed-relative-latency' and 'G1' not in s['gate_passed'])
check('p2_frozen_c1_with_risk',s['p2_v3']['frozen'] and s['best']['id']=='C1' and s['best']['flags']==[] and bool(s['best']['g1_risk']))
tree=ast.parse(Path('src/lifemate/cli.py').read_text())
defaults=[kw.value.value for node in ast.walk(tree) if isinstance(node,ast.Call) and any(isinstance(arg,ast.Constant) and arg.value=='--controller' for arg in node.args) for kw in node.keywords if kw.arg=='default' and isinstance(kw.value,ast.Constant)]
check('failed_g1_default_preserved',defaults==['baseline'] and d['default_decision']['changed'] is False)
check('full228_tests_no_skips','Ran 228 tests' in (V/'unittest.log').read_text() and (V/'unittest.log').read_text().rstrip().endswith('OK') and 'skipped=' not in (V/'unittest.log').read_text())
check('ruff_lint_pass',(V/'ruff-check.log').read_text().strip()=='All checks passed!')
check('ruff_format_pass','106 files already formatted' in (V/'ruff-format.log').read_text())
check('handoff_bounded',len(Path('research/lifemate/HANDOFF.md').read_text().splitlines())<=150)
check('candidate_and_control_pids_absent',all(process_identity(p) is None for p in [44118,44121,52551,52552]))
check('no_untracked_source_changes',not subprocess.check_output(['git','diff','HEAD','--','src','scripts','tests'],text=True).strip())
criteria={
 'reservation_and_both_runs_journaled_dev_b_exactly2':{'status':'PASS','evidence':'Pair/member reservations precede both runs; each member has one launch and one completed aggregate; historical1+pair1=2, no new reservation.'},
 'g1_decision_all_v3_checks_recorded':{'status':'PASS','evidence':'research/lifemate/g1-decision-01.json records all8 checks; FAIL on both dev-B relative latency guards. Legacy report preserved.'},
 'conditional_default_switch_tests_and_ruff':{'status':'PASS','evidence':'Switch condition not met: G1 failed. Baseline default and source remain unchanged;228 full unittest/no skips and Ruff lint/format pass.'},
 'commit_pushed':{'status':'PENDING','evidence':'Precommit verification only.'}
}
if post:
    remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/codex/lifemate-autopilot'],text=True).split()[0]
    (V/'remote-head.log').write_text(remote+'\n')
    check('commit_pushed_remote_matches',head==remote)
    check('clean_worktree',not subprocess.check_output(['git','status','--porcelain'],text=True).strip())
    changed=set(subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r',head],text=True).splitlines())
    expected={'research/lifemate/HANDOFF.md','research/lifemate/experiments.jsonl','research/lifemate/g1-c1-dev-b-gold-summary-01.json','research/lifemate/g1-decision-01.json','research/lifemate/g1-v3-gate-01.json','research/lifemate/g1-legacy-gate-01.json'}
    check('commit_only_expected_aggregate_files',changed==expected)
    criteria['commit_pushed']={'status':'PASS','commit':head,'remote_head':remote}
report={'task':'T008','at':now(),'status':'DONE' if post else 'PRECOMMIT_PASS','passed':all(checks.values()),'checks':checks,'passed_checks':len(checks),'acceptance_criteria':criteria,'g1_passed':False,'dev_b_uses':2,'validation_uses':0,'code_changed':False,'model_jobs_launched':0,'new_heldout_uses':0,'commit':head}
atomic_write(V/('acceptance.json' if post else 'precommit.json'),report)
if post:
    def patch(s):
        s['t008_verification'].update(at=report['at'],status='DONE',commit=head,remote_head=remote,acceptance=str(V/'acceptance.json'),passed_checks=len(checks))
        s['last_checkpoint_commit']=head
        return s
    update_state('outputs/autopilot-state.json',patch)
    handoff=f'''# T008 — DONE
- Commit {head}, pushed; origin/codex/lifemate-autopilot matches; clean worktree.
- G1 DECIDED FAIL on dev-B relative latency; all v3 7.3 checks recorded in research/lifemate/g1-decision-01.json.
- Both reserved runs complete80/80; baseline24.518939 vs C1 31.500000, delta+6.981061 (>=5 PASS).
- Paired bootstrap1000 seed2026:CI95[-1.352746,15.299053],13 higher/6 lower/61 equal.
- Candidate timeouts4 vs2; P9529.3970s vs27.8943s (limit28.8943s):both relative guards FAIL.
- Five dev-A requirements PASS; legacy G1 also FAIL and preserved in g1-legacy-gate-01.json.
- Baseline CLI default retained because G1 failed; no source changes. C1 frozen fallback with explicit latency risk.
- Never repeat either completed dev-B config. No new reservation/inference/evaluation rerun;dev-B exactly2/6,validation0/2.
- Pair/member reservations, both launches, both completed aggregates and decision each journaled once.
- Candidate35 integrity checks PASS;80 predictions/traces,202 actual calls preserved;baseline190 calls unchanged.
- Inference snapshot outputs/g1-source-01/lifemate verified; evaluator used snapshot;T006/ASR live source unchanged.
- Summaries research/lifemate/g1-{{control,c1}}-dev-b-gold-summary-{{02,01}}.json; raw artifacts remain ignored.
- Candidate52551/52552(start20:24:52)absent,exit0 at20:44:55;control44118/44121 absent,exit0 at19:52:55.
- Logs outputs/logs/g1-c1-dev-b-gold-01-worker.log and -supervisor.log;inspect tail -n5 only.
- Separate T009 ASR62063/62064(start21:02:22)exited0 at21:13:58;3516/3516 progress;T009 owns final audit/journal.
- No T008 job remains. Existing T010 G3/T011 G2 next;G1 decided but NOT passed,do not reopen P2.
- 228 full unittest/no skips,Ruff lint+format106 files PASS; no conditional default-switch tests needed.
- Verify .codex-orchestrator/verification/T008-final-01/acceptance.json and acceptance.log:all4 criteria PASS.
- Evidence commands.txt,candidate-integrity.log,evaluate-candidate.log,diagnose-pair.log,gate-v3.log,gate-legacy.log.
- Also unittest.log,ruff-check.log,ruff-format.log,precommit.json,commit.log,push.log,remote-head.log.
- Failed local save attempts were syntax/schema errors before writes;save-decision-04.log succeeded;no model rerun.
- splits,read-only queue,user prompt,historical journal and prior outputs preserved. No followups or other task work.
- Gold train-proxy/M3 evidence only;no official/audio/CUDA/G5 pass asserted.
'''
    assert len(handoff.splitlines())<=40
    hp=Path('.codex-orchestrator/handoffs/T008.md');tmp=hp.with_suffix('.tmp');tmp.write_text(handoff);os.replace(tmp,hp)
    result={'status':'DONE','summary':f'G1 decided FAIL: C1 31.500000 vs baseline24.518939 (+6.981061), but timeouts4>2 and P9529.3970s>28.8943s limit. Both80-sample runs and reservations journaled exactly once;dev-B2/6,validation0/2. Baseline CLI default retained;C1 fallback risk recorded.228 tests and Ruff pass;commit {head[:7]} pushed and verified.','evidence':[str(V/'acceptance.json'),str(V/'acceptance.log'),'research/lifemate/g1-decision-01.json','research/lifemate/g1-c1-dev-b-gold-summary-01.json',str(V/'unittest.log'),str(V/'ruff-check.log'),str(V/'ruff-format.log'),str(V/'push.log'),str(V/'remote-head.log'),head],'recheck_after_s':1800,'followups':[]}
    atomic_write('.codex-orchestrator/results/T008.json',result)
print(json.dumps({'status':report['status'],'checks_passed':len(checks),'criteria':{k:v['status'] for k,v in criteria.items()},'g1_passed':False,'dev_b_uses':2,'commit':head}))
