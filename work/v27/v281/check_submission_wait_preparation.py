"""Separate review of only the new user-directed terminal-submission prerequisite."""
import ast
from common import ROOT,HERE,load,sha,write,now
from submission_wait import select_jobs

old_path=HERE/'user-wait-history/model_choice-v281-at1800.py'
prior_path=ROOT/'outputs/handoff/v22/C/v27C-v281-final-preparation.json'
prior=load(prior_path)
assert prior['verdict']=='GO' and prior['separate_checker']
assert sha(old_path)==prior['source_sha256']['model_choice.py']
expected=old_path.read_text().replace(
    'from swap_policy import BUS, FREEZE, leaderboard, require_intake\n',
    'from swap_policy import BUS, FREEZE, leaderboard, require_intake\nfrom submission_wait import require_all_terminal\n')
expected=expected.replace("    assert now() >= FREEZE, 'Never freeze before18:00'\n",
    "    assert now() >= FREEZE, 'Never freeze before18:00'\n    waited = require_all_terminal()\n")
expected=expected.replace("    selected = {'candidate': key, 'scoreboard': rows, 'selected_score': best,\n",
    "    selected = {'candidate': key, 'scoreboard': rows, 'selected_score': best, 'wait_for_submissions': waited,\n")
expected=expected.replace('def freeze_swap(checker=False):\n',
    'def freeze_swap(checker=False):\n    waited = require_all_terminal()\n')
expected=expected.replace("    assert review['choice_sha256'] == sha(HERE / 'model-choice.json')\n",
    "    assert review['choice_sha256'] == sha(HERE / 'model-choice.json')\n    assert choice['wait_for_submissions'] == review['wait_for_submissions'] == waited\n")
assert (HERE/'model_choice.py').read_text()==expected
assert sha(HERE/'swap_policy.py')==prior['source_sha256']['swap_policy.py']
for key,pin in prior['C4_checker_sha256'].items():
    assert sha(HERE/'swap-tools'/key/'checker'/f'{key}-final-v281.py')==pin
guard=(HERE/'submission_wait.py').read_text()
ast.parse(guard);ast.parse(expected)
for fragment in ('len(jobs)==15',"collection['remote_status'] in TERMINAL",
                 "review['collection_sha256'] == collection_pin",'raw.is_relative_to(collected.resolve())',
                 'sha(raw)==pin',"'all_registered_jobs_terminal_and_reviewed':True"):
    assert fragment in guard
actual_jobs=select_jobs(load(HERE/'parity-registry.json')['jobs'])
assert len(actual_jobs)==15 and {r['candidate'] for r in actual_jobs}=={'s81','s82','s83'}
for row in actual_jobs:
    review=load(ROOT/'outputs/handoff/v22/C'/f"v27C-{row['job']}-launch-v281.json")
    assert review['verdict']=='GO' and review['separate_checker']
log=HERE/'submission-wait-tests-r03.log'
assert 'Ran 8 tests' in log.read_text() and log.read_text().rstrip().endswith('OK')
assert not (HERE/'model-choice.json').exists() and not (HERE/'swap-freeze.json').exists()
write(ROOT/'outputs/handoff/v22/C/v27C-v281-wait-submissions-preparation-r02.json',{
    'time':now().isoformat(),'verdict':'GO','separate_checker':True,
    'authority_sha256':sha(HERE/'user-wait-submissions.json'),'prior_preparation_sha256':sha(prior_path),
    'source_sha256':{p:sha(HERE/p) for p in ('submission_wait.py','model_choice.py','test_submission_wait_r02.py')},
    'tests':8,'test_log_sha256':sha(log),'score_policy_and_C4_unchanged':True,
    'supersedes_receipt_sha256':sha(ROOT/'outputs/handoff/v22/C/v27C-v281-wait-submissions-preparation.json'),
    'actual_registry_jobs':len(actual_jobs),'optional_unlaunched_s84_excluded':True,
    'scope':'Defer choice/freeze until all fifteen existing submission jobs are terminal and raw-reviewed; no actual choice or ship approval.'})
print({'verdict':'GO','tests':8,'actual_jobs':15,'freeze_done':False,'score_policy_and_C4_unchanged':True})
