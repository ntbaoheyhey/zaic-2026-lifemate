import hashlib
import json
import subprocess
from pathlib import Path

v = Path('.codex-orchestrator/verification/T005-e9-skip-01')
b = json.loads((v / 'before.json').read_text())
s = json.loads(Path('outputs/autopilot-state.json').read_text())
r = json.loads(Path('research/lifemate/e9-dev-a-skip-01.json').read_text())
h = Path('research/lifemate/HANDOFF.md').read_text()
checks = {}
checks['correct_branch'] = subprocess.check_output(['git', 'branch', '--show-current'], text=True).strip() == 'codex/lifemate-autopilot'
checks['protected_files_unchanged'] = all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == digest for p, digest in b['protected_sha256'].items())
for k in ['p2_v3', 'p2_stop', 'best', 'dev_b_uses', 'validation_uses', 'reserved_runs', 'queue', 'g1_pairs']:
    checks[k + '_unchanged'] = s[k] == b['state'][k]
checks['no_unrelated_state_change'] = all(s[k] == val for k, val in b['state'].items() if k not in ['completed_steps', 'next_step', 'last_update'])
checks['plateau_reached'] = s['p2_v3']['consecutive_discards'] == 3 and s['p2_v3']['plateau_reached'] and s['p2_v3']['frozen']
checks['skip_report_eligibility'] = r['status'] == 'SKIPPED' and r['eligibility']['permitted'] is False and r['eligibility']['plateau_not_reached'] is False
checks['state_records_skip'] = s['t005_verification']['status'] == 'DONE' and s['t005_verification']['decision'] == r['decision']
checks['handoff_records_skip'] = 'T005 DONE:skip E9' in h and 'Da bo qua vi vuot gioi han: T005/E9' in h
checks['handoff_at_most_150_lines'] = len(h.splitlines()) <= 150
checks['no_E9_model_or_heldout_use'] = r['execution']['model_jobs_launched'] == r['execution']['smoke_samples'] == r['execution']['full_samples'] == r['budgets']['additional_heldout_uses'] if 'additional_heldout_uses' in r['budgets'] else r['execution']['model_jobs_launched'] == r['execution']['smoke_samples'] == r['execution']['full_samples'] == r['budgets']['additional_dev_b_uses'] == r['budgets']['additional_validation_uses'] == 0
journal = Path('research/lifemate/experiments.jsonl').read_bytes()
checks['journal_old_bytes_preserved'] = hashlib.sha256(journal[:b['journal_bytes']]).hexdigest() == b['journal_sha256']
added = [json.loads(line) for line in journal[b['journal_bytes']:].splitlines()]
checks['exactly_one_skip_event'] = len(added) == 1 and added[0]['id'] == 'T005-E9-skip-01' and added[0]['kind'] == 'experiment-skip-no-run' and added[0]['samples'] == 0
checks['three_prior_discards_in_journal'] = [x['id'] for x in r['discard_evidence']] == b['discard_ids'] and all(x['decision'] == 'discard' for x in r['discard_evidence'])
checks['no_quality_claim_from_skip'] = r['execution']['quality_decision'].startswith('unmeasured;')
checks['full_unittest_passed'] = 'Ran 225 tests' in (v / 'unittest.log').read_text() and (v / 'unittest.log').read_text().rstrip().endswith('OK')
checks['ruff_lint_passed'] = 'All checks passed!' in (v / 'ruff-check.log').read_text()
checks['ruff_format_passed'] = '106 files already formatted' in (v / 'ruff-format.log').read_text()
diff = subprocess.run(['git', 'diff', '--check'], text=True, capture_output=True)
(v / 'diff-check.log').write_text(diff.stdout + diff.stderr)
checks['git_diff_check'] = diff.returncode == 0
changed = subprocess.check_output(['git', 'status', '--porcelain'], text=True).splitlines()
allowed = {'research/lifemate/HANDOFF.md', 'research/lifemate/experiments.jsonl', 'research/lifemate/e9-dev-a-skip-01.json'}
checks['only_expected_tracked_changes'] = {line[3:] for line in changed} == allowed
result = {'task': 'T005', 'stage': 'precommit', 'checks': checks, 'all_pass': all(checks.values()),
          'acceptance': {'152_run_or_limits_skip': 'PASS: documented v3 plateau skip, no E9 model run',
                         'state_and_HANDOFF_updated': 'PASS' if checks['state_records_skip'] and checks['handoff_records_skip'] else 'FAIL',
                         'commit_pushed': 'PENDING: see final.json after commit and remote verification'}}
(v / 'precommit.json').write_text(json.dumps(result, indent=2) + chr(10))
print(json.dumps({'checks': len(checks), 'all_pass': result['all_pass'], 'failed': [k for k, val in checks.items() if not val]}))
assert result['all_pass']
