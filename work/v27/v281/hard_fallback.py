"""Use preserved c720 only if a selected swap misses the22:00 C4 deadline."""
import json
import os
import sys
from datetime import datetime
from common import ROOT, HERE, load, sha, write, now
from swap_policy import BUS

HARD = datetime.fromisoformat('2026-11-16T22:00:00+07:00')


def allowed(stamp, current_key, c4):
    if stamp < HARD or current_key not in ('s81', 's82', 's83'):
        return False
    return not (c4 and c4.get('verdict') == 'GO' and datetime.fromisoformat(c4['time']) <= HARD)


def binding():
    c4path = BUS / 'C/v27C-c720-final-v279.json'; c4 = load(c4path)
    assert c4['verdict'] == 'GO' and c4['separate_checker'] and c4['stage'] == 'C4-c720'
    context = ROOT / 'outputs/release/v27-g1d-c720/context-v279'
    release, config = load(context / 'release.json'), load(context / 'config/controller.json')
    assert sha(context / 'release.json') == c4['release_sha256']
    score = load(ROOT / 'outputs/public/v28-final/18-c720-final-parity.score.json')
    scorepath = BUS / 'C/v27C-file18-score-v28.json'; checked = load(scorepath)
    assert checked['verdict'] == 'GO' and checked['separate_checker']
    assert score['public_score'] == checked['public_score'] == 58.33
    assert sha(ROOT / score['file']) == score['sha256'] == checked['sha256']
    archive = ROOT / c4['archive']
    assert archive.is_file() and not archive.is_symlink() and archive.stat().st_size == c4['bytes']
    value = {'candidate': 'G1d-c720', 'initializer': 'F5', 'alpha': 1,
             'public_reference_score': 58.33, 'public_reference_sha256': c4['public_reference_sha256'],
             'source_commit': c4['source_commit'], 'release_sha256': c4['release_sha256'],
             'model_files_sha256': {k: v['files_sha256'] for k, v in release['models'].items()},
             **{k: c4[k] for k in ('archive', 'bytes', 'md5', 'sha256', 'image_id')}, 'C4_sha256': sha(c4path),
             'final_public_file': score['file'], 'final_public_sha256': score['sha256'], 'final_public_score': 58.33,
             'final_public_score_checker_sha256': sha(scorepath)}
    flags = {'controller_commit': release['controller_commit'], 'config': config,
             'config_sha256': sha(context / 'config/controller.json'),
             'production_watchdog_seconds': release['watchdog_seconds'], 'internal_seconds': release['internal_seconds'],
             'context_limit': release['context_limit']}
    assert flags['controller_commit'] == '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
    assert config['max_recovery_calls'] == 3 and config['flags'] == {
        'recover_empty_search': True, 'date_table': True, 'untranslated_fallback': False}
    return value, flags


def run(checker=False):
    assert now() >= HARD, 'Never apply the hard fallback early'
    choice = load(HERE / 'model-choice.json'); prior_key = choice['candidate']
    source_check = load(BUS / 'C/v27C-v281-model-choice.json')
    assert source_check['verdict'] == 'GO' and source_check['separate_checker']
    assert source_check['choice_sha256'] == sha(HERE / 'model-choice.json')
    failed_path = BUS / 'C' / f'v27C-{prior_key}-final-v279.json'
    failed = load(failed_path) if failed_path.exists() else None
    assert allowed(now(), prior_key, failed), 'Selected swap already has on-time C4 or no swap was selected'
    final, flags = binding()
    path = BUS / 'A2B.json'; backup = HERE / 'A2B-before-hard-fallback.json'
    receipt_path = HERE / 'hard-fallback.json'
    if not checker:
        current = load(path)
        assert current['final_llm']['candidate'] == prior_key
        with backup.open('xb') as stream: stream.write(path.read_bytes())
        current.update(final_llm=final, final_flags=flags, final_selection_version='v28.1-hard-fallback',
                       final_selection_at=now().isoformat(), updated_at=now().isoformat())
        temp = path.with_suffix('.v281-hard-fallback.tmp'); write(temp, current); os.replace(temp, path)
        write(receipt_path, {'time': now().isoformat(), 'status': 'AWAIT_CHECKER', 'candidate': 'c720',
              'previous_candidate': prior_key, 'A2B_sha256': sha(path), 'backup_sha256': sha(backup),
              'final_llm': final, 'final_flags': flags,
              'previous_C4_sha256': sha(failed_path) if failed_path.exists() else None})
    else:
        receipt = load(receipt_path); before, current = load(backup), load(path)
        assert receipt['previous_candidate'] == before['final_llm']['candidate'] == prior_key
        assert receipt['A2B_sha256'] == sha(path) and receipt['backup_sha256'] == sha(backup)
        assert current['final_llm'] == receipt['final_llm'] == final and current['final_flags'] == receipt['final_flags'] == flags
        assert receipt['previous_C4_sha256'] == (sha(failed_path) if failed_path.exists() else None)
        ignored = {'final_llm', 'final_flags', 'final_selection_version', 'final_selection_at', 'updated_at'}
        assert {k: v for k, v in current.items() if k not in ignored} == {k: v for k, v in before.items() if k not in ignored}
        write(BUS / 'C/v27C-v281-hard-fallback.json', {'time': now().isoformat(), 'verdict': 'GO',
              'separate_checker': True, 'candidate': 'c720', 'final_llm': 'G1d-c720', 'previous_candidate': prior_key,
              'A2B_sha256': sha(path), 'receipt_sha256': sha(receipt_path), 'backup_sha256': sha(backup),
              'unrelated_historical_keys_preserved': True, 'C4_sha256': final['C4_sha256'],
              'archive': final['archive'], 'md5': final['md5'], 'no_new_archive': True})
    print(json.dumps({'candidate': 'c720', 'verdict': 'GO' if checker else 'AWAIT_CHECKER',
                      'reason': 'Selected swap missed22:00 C4 deadline', 'md5': final['md5']}))


if __name__ == '__main__':
    run('--checker' in sys.argv)
