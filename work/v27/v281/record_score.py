"""Record one explicitly reported W4b score with one Monday debit, or check it."""
import argparse
import decimal
import fcntl
import json
import os
import re
from common import ROOT, HERE, job, load, sha, write, now


def parse_score(text):
    score = decimal.Decimal(text)
    if not score.is_finite() or not 0 <= score <= 100:
        raise ValueError('Require a finite public score between zero and one hundred')
    return float(score)


def debit(text):
    match = re.match(r'Sun left (\d+) / 12 \| Mon left (\d+) / 20\n', text)
    if not match or int(match[2]) < 1:
        raise ValueError('Require the actual positive Monday balance')
    before = int(match[2]); after = before - 1
    return text[:match.start(2)] + str(after) + text[match.end(2):], before, after


def record(key, reported, checker=False):
    score = parse_score(reported); name = job(key)
    bus = ROOT / 'outputs/handoff/v22'
    ready_path = bus / 'C' / f'v27C-{key}-public-handoff-v281.json'
    ready = load(ready_path)
    assert ready['verdict'] == 'GO' and ready['separate_checker'] and ready['job'] == name
    assert sha(ROOT / ready['file']) == ready['sha256']
    dest = HERE / 'scores' / key
    score_path = ROOT / 'outputs/public' / (name + '.score.json')
    marker = f'V281-SCORE-{key}-{ready["sha256"]}'
    if checker:
        value = load(score_path); receipt = load(dest / 'recorded.json')
        assert value['public_score'] == score and value['user_reported_text'] == reported
        assert value['file'] == ready['file'] and value['sha256'] == ready['sha256']
        before = (dest / 'PUBLIC-BUDGET.before.md').read_text()
        changed, old, new = debit(before)
        assert (old, new) == (receipt['Monday_before'], receipt['Monday_after'])
        for filename in ('PUBLIC.md', 'PUBLIC-BUDGET.md'):
            after = (bus / filename).read_text()
            baseline = changed if filename == 'PUBLIC-BUDGET.md' else (dest / 'PUBLIC.before.md').read_text()
            assert after == baseline + receipt['ledger_entry'] and after.count(marker) == 1
        assert sha(score_path) == receipt['score_receipt_sha256']
        write(bus / 'C' / f'v27C-{key}-score-v281.json', {
            'time': now().isoformat(), 'verdict': 'GO', 'separate_checker': True,
            'candidate': key, 'job': name, 'file': ready['file'], 'sha256': ready['sha256'],
            'public_score': score, 'user_reported_text': reported, 'Monday_before': old, 'Monday_after': new,
            'score_receipt_sha256': sha(score_path), 'one_debit_verified': True,
            'submission_timestamp_inferred': False, 'producer_metrics_read': False})
        print(json.dumps({'candidate': key, 'verdict': 'GO', 'public_score': score, 'Monday_left': new}))
        return
    assert not score_path.exists() and not dest.exists(), 'Already recorded or partial; never debit twice'
    stamp = now().isoformat()
    with (bus / 'PUBLIC.md.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        public, budget = (bus / 'PUBLIC.md').read_text(), (bus / 'PUBLIC-BUDGET.md').read_text()
        assert marker not in public and marker not in budget
        revised, before, after = debit(budget)
        dest.mkdir(parents=True)
        (dest / 'PUBLIC.before.md').write_text(public)
        (dest / 'PUBLIC-BUDGET.before.md').write_text(budget)
        entry = (f'\n\n## {marker}\n\nUser reported {reported} at {stamp} for {ready["file"]}, '
                 f'SHA256 {ready["sha256"]}. Monday {before} -> {after}, charged exactly once; '
                 'submission timestamp unspecified. No production30-second or private score is inferred.\n')
        value = {'time': stamp, 'job': name, 'candidate': key, 'file': ready['file'], 'sha256': ready['sha256'],
            'public_score': score, 'user_reported_text': reported, 'source': 'explicit user report in current chat',
            'submission_timestamp': None, 'Monday_before': before, 'Monday_after': after,
            'handoff_checker_sha256': sha(ready_path), 'budget_debit': 1}
        write(score_path, value)
        for filename, content in [('PUBLIC.md', public + entry), ('PUBLIC-BUDGET.md', revised + entry)]:
            path = bus / filename; temp = path.with_suffix('.v281-' + key + '.tmp')
            with temp.open('x') as stream: stream.write(content)
            os.replace(temp, path)
        write(dest / 'recorded.json', {'time': stamp, 'Monday_before': before, 'Monday_after': after,
            'ledger_entry': entry, 'score_receipt_sha256': sha(score_path), 'marker': marker})
    print(json.dumps({'candidate': key, 'status': 'RECORDED_AWAIT_CHECKER', 'public_score': score, 'Monday_left': after}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('candidate', choices=['s81', 's82', 's83'])
    parser.add_argument('user_reported_score'); parser.add_argument('--checker', action='store_true')
    args = parser.parse_args(); record(args.candidate, args.user_reported_score, args.checker)
