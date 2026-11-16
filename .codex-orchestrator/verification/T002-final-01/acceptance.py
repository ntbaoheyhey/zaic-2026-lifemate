import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path('scripts').resolve()))
from autopilot_state import atomic_write, now, update_state
from lifemate.run_io import atomic_bytes

base = Path('.codex-orchestrator/verification/T002-final-01')
read = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
checks = {}

def check(name, value):
    checks[name] = bool(value)
    print(('PASS ' if value else 'FAIL ') + name)
    assert value, name

state = read('outputs/autopilot-state.json')
before = read(base / 'state-before.json')
summary = read('research/lifemate/e2n-ask-continues-dev-a-summary.json')
verified = read(base / 'completion-verification.json')
diagnosis = read('outputs/e2n-vs-c1-dev-a-diagnosis-01.json')
gate = read('research/lifemate/e2n-dev-a-gate-01.json')
pre = read('.codex-orchestrator/verification/T002-resume-01/preflight.json')
head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
remote = subprocess.run(['git', 'ls-remote', 'origin', 'refs/heads/codex/lifemate-autopilot'], capture_output=True, text=True, check=True)
(base / 'remote-head.log').write_text(remote.stdout + remote.stderr)
check('branch_autopilot', subprocess.check_output(['git', 'branch', '--show-current'], text=True).strip() == 'codex/lifemate-autopilot')
check('remote_matches_commit', remote.stdout.split()[0] == head)
check('clean_worktree', not subprocess.check_output(['git', 'status', '--porcelain'], text=True).strip())
expected = {'research/lifemate/HANDOFF.md', 'research/lifemate/experiments.jsonl', 'research/lifemate/e2n-ask-continues-dev-a-summary.json', 'research/lifemate/e2n-dev-a-gate-01.json'}
changed = set(subprocess.check_output(['git', 'diff-tree', '--no-commit-id', '--name-only', '-r', head], text=True).splitlines())
check('only_aggregate_and_handoff_files_committed', changed == expected)
check('all_29_integrity_checks_pass', verified['passed'] and len(verified['checks']) == 29 and all(verified['checks'].values()))
check('152_predictions_and_matching_traces', verified['paired_samples'] == 152 and verified['checks']['e2n_trace_calls_match_predictions'])
check('completed_artifacts_unchanged', all(sha(p) == info['sha256'] for p, info in summary['artifacts'].items()))
check('original87_prefixes_preserved', all(hashlib.sha256(Path(p).read_bytes()[:info['bytes']]).hexdigest() == info['sha256'] for p, info in pre['artifacts_before'].items()))
old = read('.codex-orchestrator/verification/T002-resume-01/run-before.json')
meta = read('outputs/e2n-dev-a-gold-01.run.json')
check('original_provenance_preserved', all(meta[k] == old[k] for k in verified['provenance_fields_compared']))
check('run_complete_and_exit0', meta['status'] == 'complete' and state['last_job']['returncode'] == 0)
check('summary_score_delta_ci_timeouts_p95_match', summary['candidate'] == diagnosis['runs'][1] and summary['control'] == diagnosis['runs'][0] and summary['paired'] == diagnosis['paired'])
check('bootstrap1000_seed2026', summary['paired']['bootstrap_repeats'] == 1000 and summary['paired']['seed'] == 2026)
check('activation_counts_match_traces', summary['activation'] == verified['activation'] and all(v['activation_events'] == v['activated_samples'] == 0 for v in summary['activation'].values()))
check('v3_decision_discard', summary['decision'] == 'discard' and summary['gate'] == gate and gate['rule_version'] == 'v3' and not gate['passed'] and not gate['checks']['gain'] and gate['checks']['relative_latency'])
journal = Path('research/lifemate/experiments.jsonl').read_bytes()
old_journal = subprocess.check_output(['git', 'show', summary['provenance']['analysis_commit'] + ':research/lifemate/experiments.jsonl'])
check('journal_one_append_only_decision', journal.startswith(old_journal) and len(journal.splitlines()) == len(old_journal.splitlines()) + 1 and json.loads(journal.splitlines()[-1])['id'] == 'E2n-dev-A-gold-01' and json.loads(journal.splitlines()[-1])['decision'] == 'discard')
check('best_retained_and_discard_counter_updated', state['best'] == before['best'] and state['best']['id'] == 'C1' and state['p2_v3']['consecutive_discards'] == 2 and not state['p2_v3']['plateau_reached'])
check('iteration_and_heldout_reservations_not_recharged', state['reserved_runs'] == before['reserved_runs'] and state['p2_v3']['new_iterations'] == before['p2_v3']['new_iterations'] == 2 and state['dev_b_uses'] == before['dev_b_uses'] == 1 and state['validation_uses'] == before['validation_uses'] == 0)
queue = {j['id']: j for j in state['queue']}
check('state_queue_completed_next_job_not_started', queue['E2n-dev-A-gold-01']['status'] == 'complete' and queue['E2n-dev-A-gold-01']['decision'] == 'discard' and queue['E3n-dev-A-gold-01']['status'] == 'planned' and state['running_jobs'] == [] and state['pending_experiment'] is None)
check('orchestrator_read_only_queue_unchanged', sha('.codex-orchestrator/queue.json') == (base / 'queue.sha256.before').read_text().strip())
check('splits_unchanged', sha('outputs/splits.json') == pre['data_hashes']['outputs/splits.json'])
handoff = Path('research/lifemate/HANDOFF.md').read_text()
check('handoff_updated_within150_lines', len(handoff.splitlines()) <= 150 and 'consecutive discards2' in handoff and 'T002 đã evaluate' in handoff)
unit = (base / 'unittest.log').read_text()
check('full211_tests_green_no_skips', 'Ran 211 tests' in unit and unit.rstrip().endswith('OK') and 'skipped=' not in unit)
check('ruff_lint_and_format_green', (base / 'ruff-check.log').read_text().strip() == 'All checks passed!' and '105 files already formatted' in (base / 'ruff-format.log').read_text())
check('tested_source_matches_final_commit', not subprocess.check_output(['git', 'diff', summary['provenance']['analysis_commit'], head, '--', 'src', 'scripts', 'tests', 'pyproject.toml'], text=True).strip())
assert all(checks.values())
at = now()
def update(s):
    s['last_checkpoint_commit'] = head
    s['t002_verification'].update(status='DONE', commit=head, remote_verified_at=at, acceptance=str(base / 'acceptance.json'), recheck_after_s=1800)
    return s
update_state('outputs/autopilot-state.json', update)
short = f'''# T002 — DONE
- Commit {head}, pushed and remote verified at {at}.
- E2n finished152/152 with matching prediction/trace calls; original87 bytes and original provenance preserved (29 checks).
- Score29.0883458647; delta0 vs C1; paired bootstrap1000 seed2026, CI95[0,0], equal152/152.
- Timeouts8 vs C1=9; P9530.0123s vs30.0214s. V3 gain fails; empty and relative latency pass.
- ask_continues:0 events/0 activated samples in candidate and C1; both executed0 ask calls.
- Decision discard; flag remains OFF; C1 retained; consecutive discards1→2 (plateau threshold3).
- Best, queue, journal and HANDOFF updated; P2 new2/10, latency1/4, dev-B1/6, validation0/2 unchanged.
- Summary research/lifemate/e2n-ask-continues-dev-a-summary.json; gate research/lifemate/e2n-dev-a-gate-01.json.
- Journal final decision id E2n-dev-A-gold-01; earlier resume/pause records and artifacts preserved.
- Supervisor9057/worker9058 started17:16:42, ended17:33:10 VN, returncode0; both absent. No job launched this entry.
- Job log outputs/logs/e2n-dev-a-gold-01-worker.log; inspect only tail -n5.
- Evidence .codex-orchestrator/verification/T002-final-01/acceptance.json and acceptance.log.
- Repro commands in that directory commands.txt; local metrics outputs/e2n-dev-a-gold-01.metrics.json.
- Paired diagnosis outputs/e2n-vs-c1-dev-a-diagnosis-01.json; per-sample details stay local.
- 211 full unittest PASS/no skips, Ruff lint/format PASS105 files; tested source unchanged through final commit.
- Test command: LIFEMATE_DATA_ROOT='/Users/bao/Downloads/train+public_test' .venv-full/bin/python -m unittest discover -s tests
- Ruff: .venv/bin/ruff check . and .venv/bin/ruff format --check .
- One test subprocess ResourceWarning; test suite still OK. No model-quality claim from tests.
- Git clean; only aggregate summary/gate/journal/HANDOFF committed; splits and read-only queue unchanged.
- Source changed for E10 only AFTER E2n completed; validate E2n against saved original source/resume commit, not current source hashes.
- Existing T003 E3n may proceed subject to smoke/provenance/budget; another discard freezes P2. Do not rerun E2n.
- T004 E9 patch still needs rebase over E10; existing task, no duplicate followup added.
- Gold train-proxy only; no audio/CUDA/G5 or official competition quality claim.
'''
assert len(short.splitlines()) <= 40
atomic_bytes('.codex-orchestrator/handoffs/T002.md', short.encode())
criteria = {'1_152_paired_samples_original_provenance': True, '2_aggregate_summary_with_score_delta_CI95_timeouts_P95_activation_committed': True, '3_journal_decision_best_plateau_queue_updated': True, '4_full_tests_ruff_green_commit_pushed': True}
acceptance = {'status': 'DONE', 'at': at, 'commit': head, 'checks': checks, 'acceptance_criteria': criteria, 'passed': all(checks.values()) and all(criteria.values()), 'test_count': 211, 'test_skips': 0, 'evidence_directory': str(base), 'command_log': str(base / 'commands.txt'), 'raw_artifacts_committed': False, 'model_started_this_entry': False, 'heldout_uses_this_entry': 0}
atomic_write(base / 'acceptance.json', acceptance)
atomic_write('.codex-orchestrator/results/T002.json', {'status': 'DONE', 'summary': 'E2n complete152/152 with original87/provenance preserved. Discard: score29.0883, delta0, CI95[0,0], ask continuation0; timeouts8, P9530.0123s. C1 retained; consecutive discards2;211 tests and Ruff pass; commit ' + head + ' pushed.', 'evidence': [str(base / 'acceptance.json'), str(base / 'acceptance.log'), str(base / 'commands.txt'), str(base / 'completion-verification.json'), str(base / 'unittest.log'), str(base / 'ruff-check.log'), str(base / 'ruff-format.log'), str(base / 'remote-head.log'), 'research/lifemate/e2n-ask-continues-dev-a-summary.json', 'research/lifemate/e2n-dev-a-gate-01.json', 'research/lifemate/experiments.jsonl: E2n-dev-A-gold-01', 'commit ' + head], 'recheck_after_s': 1800, 'followups': []})
for name in criteria:
    print('PASS acceptance ' + name)
print('DONE ' + head)
