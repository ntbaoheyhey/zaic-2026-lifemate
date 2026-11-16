"""Record/check the18:00 choice from every exact score and timing receipt."""
import json
import os
import sys
from common import ROOT, HERE, load, sha, write, now
from swap_policy import BUS, FREEZE, leaderboard, require_intake
from submission_wait import require_all_terminal
from qualified_choice import qualified_leaderboard


def choose(checker=False):
    assert now() >= FREEZE, 'Never freeze before18:00'
    waited = require_all_terminal()
    rows, best = leaderboard()
    rows, best = qualified_leaderboard(rows)
    key = best['candidate'] if best else 'c720'
    selected = {'candidate': key, 'scoreboard': rows, 'selected_score': best, 'wait_for_submissions': waited,
                'rule': 'Highest reported-by17:30 score>=58.83 with independent full-parity GO and numeric timing<=1/<=70; tie fewer timeouts, fewer slow, candidate key',
                'fallback': 'c720 at22:00 if selected swap lacks full C4',
                'final_archive_ready': key == 'c720'}
    if best:
        intake = require_intake(key)
        selected['intake_sha256'] = sha(HERE / 'swap-intake.json')
        selected['export_release_sha256'] = intake['export_release_sha256']
    path = HERE / 'model-choice.json'
    if not checker:
        write(path, {'time': now().isoformat(), 'verdict': 'AWAIT_CHECKER', **selected})
    else:
        actual = load(path)
        assert all(actual[k] == value for k, value in selected.items())
        write(BUS / 'C/v27C-v281-model-choice.json', {'time': now().isoformat(), 'verdict': 'GO',
              'separate_checker': True, 'choice_sha256': sha(path), **selected})
    print(json.dumps({'candidate': key, 'verdict': 'GO' if checker else 'AWAIT_CHECKER',
                      'next': 'Run existing c720 freeze producer/checker' if key == 'c720' else 'Freeze exact swap binding then complete selected archive by21:30/hard22:00'}))


def freeze_swap(checker=False):
    waited = require_all_terminal()
    choice = load(HERE / 'model-choice.json')
    review = load(BUS / 'C/v27C-v281-model-choice.json')
    assert now() >= FREEZE and review['verdict'] == 'GO' and review['separate_checker']
    assert review['choice_sha256'] == sha(HERE / 'model-choice.json')
    assert choice['wait_for_submissions'] == review['wait_for_submissions'] == waited
    key = choice['candidate']; assert key in ('s81', 's82', 's83')
    intake = require_intake(key)
    source = HERE / 'qualification' / key / 'source'
    release, config = load(source / 'release.json'), load(source / 'config/controller.json')
    assert release['reference_public_sha256'] == intake['selected']['sha256']
    assert config['flags'] == {'recover_empty_search': True, 'date_table': True, 'untranslated_fallback': False}
    assert config['max_recovery_calls'] == 3
    binding = {'candidate': key, 'initializer': 'F5', 'alpha': 1,
               'public_reference_score': intake['selected']['score'], 'public_reference_sha256': intake['selected']['sha256'],
               'source_commit': release['source_commit'], 'qualified_release_sha256': sha(source / 'release.json'),
               'model_files_sha256': {k: v['files_sha256'] for k, v in release['models'].items()},
               'export_release_sha256': intake['export_release_sha256'], 'archive_status': 'PENDING_C4',
               'hard_deadline_fallback': 'c720', 'model_choice_checker_sha256': sha(BUS / 'C/v27C-v281-model-choice.json')}
    flags = {'controller_commit': release['controller_commit'], 'config': config,
             'config_sha256': sha(source / 'config/controller.json'),
             'production_watchdog_seconds': release['watchdog_seconds'], 'internal_seconds': release['internal_seconds'],
             'context_limit': release['context_limit']}
    path = BUS / 'A2B.json'; backup = HERE / 'A2B-before-swap-freeze.json'
    if not checker:
        current = load(path)
        assert not current.get('final_llm') and not current.get('final_flags')
        with backup.open('xb') as stream: stream.write(path.read_bytes())
        current.update(final_llm=binding, final_flags=flags, final_selection_version='v28.1',
                       final_selection_at=now().isoformat(), updated_at=now().isoformat())
        temp = path.with_suffix('.v281-swap-freeze.tmp')
        write(temp, current); os.replace(temp, path)
        write(HERE / 'swap-freeze.json', {'time': now().isoformat(), 'status': 'AWAIT_CHECKER',
              'A2B_sha256': sha(path), 'backup_sha256': sha(backup), 'binding': binding, 'flags': flags})
    else:
        before, actual = load(backup), load(path)
        receipt = load(HERE / 'swap-freeze.json')
        assert receipt['A2B_sha256'] == sha(path) and receipt['backup_sha256'] == sha(backup)
        assert actual['final_llm'] == receipt['binding'] == binding and actual['final_flags'] == receipt['flags'] == flags
        ignored = {'final_llm', 'final_flags', 'final_selection_version', 'final_selection_at', 'updated_at'}
        assert {k: v for k, v in before.items() if k not in ignored} == {k: v for k, v in actual.items() if k not in ignored}
        assert flags['controller_commit'] == '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
        write(BUS / 'C/v27C-v281-swap-freeze.json', {'time': now().isoformat(), 'verdict': 'GO',
              'separate_checker': True, 'candidate': key, 'A2B_sha256': sha(path),
              'exact_export_and_public_bound': True, 'unrelated_historical_keys_preserved': True,
              'archive_status': 'PENDING_C4'})
    print(json.dumps({'candidate': key, 'verdict': 'GO' if checker else 'AWAIT_CHECKER', 'archive_status': 'PENDING_C4'}))


if __name__ == '__main__':
    if '--freeze-swap' in sys.argv:
        freeze_swap('--checker' in sys.argv)
    else:
        choose('--checker' in sys.argv)
