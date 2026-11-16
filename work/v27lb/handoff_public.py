"""Publish checked public bytes and record an uncharged submission handoff."""
import argparse
import hashlib
import json
import re
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).parent
BUS = ROOT / 'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checker')
    parser.add_argument('filename')
    args = parser.parse_args()
    assert re.fullmatch(r'\d\d-[a-z0-9-]+[.]jsonl', args.filename)
    review_path = (ROOT / args.checker).resolve()
    assert review_path.parent == (BUS / 'C').resolve() and review_path.name.startswith('v27C-')
    review = load(review_path)
    assert review['verdict'] == review['delivery_verdict'] == 'GO'
    assert review['separate_checker'] is True and review['producer_metrics_read'] is False
    assert review['delivery_policy'] == 'v27.9 section P'
    assert review['kit_validation']['samples'] == 634 and review['kit_validation']['kit_validation_exit'] == 0
    assert review['measurement_source_sha256'] == sha(HERE / 'measure_public.py')
    assert review['policy_source_sha256'] == sha(HERE / 'public_policy.py')
    job = review['job']
    directory = ROOT / 'outputs/kaggle' / job
    assert sha(directory / 'launch/plan.local.json') == review['plan_sha256']
    assert sha(directory / 'collected/collection.json') == review['collection_sha256']
    source = (ROOT / review['file']).resolve()
    assert source.is_relative_to(HERE.resolve()) and sha(source) == review['sha256']
    out = ROOT / 'outputs/public/v27.9-nop-tiep'
    receipt = out / (args.filename.removesuffix('.jsonl') + '.handoff.json')
    assert not receipt.exists(), 'This file was already handed; preserve its delivery record'
    stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
    past = [load(p) for p in out.glob('*.handoff.json')]
    if past:
        assert stamp - max(datetime.fromisoformat(r['time']) for r in past) >= timedelta(minutes=20)
    budget = BUS / 'PUBLIC-BUDGET.md'
    text = budget.read_text()
    assert review['sha256'] not in text, 'The same bytes were already handed'
    assert text.startswith('Sun left ') and '| Mon left ' in text.splitlines()[0]
    out.mkdir(exist_ok=True)
    destination = out / args.filename
    assert not destination.exists()
    shutil.copyfile(source, destination)
    assert sha(destination) == review['sha256']
    relative = str(destination.relative_to(ROOT))
    counts, a152 = review['counters'], review['A152']
    reason = (f"{job}; {review['line']}; A152 {a152['status']} delta {a152['delta']}; "
              f"timeout50 {counts['timeouts_at_50s']}, T4 slow {counts['samples_over_27_5s_on_t4']}")
    row = f"| {stamp.isoformat()} | {relative} | {review['sha256']} | {reason} | Awaiting user report; not charged |\n"
    marker = '\nEarlier scores retained for provenance (before the reset):'
    assert text.count(marker) == 1
    before, after = text.split(marker)
    budget.write_text(before.rstrip() + '\n' + row + marker + after)
    entry = {'time': stamp.isoformat(), 'job': job, 'file': relative, 'sha256': review['sha256'],
             'checker': str(review_path.relative_to(ROOT)), 'checker_sha256': sha(review_path),
             'A152': a152, 'timeouts50': counts['timeouts_at_50s'],
             't4_slow': counts['samples_over_27_5s_on_t4'], 'reason': reason,
             'submitted': False, 'public_score': None, 'slot_charged': False}
    receipt.write_text(json.dumps(entry, indent=2) + '\n')
    with (BUS / 'PUBLIC.md').open('a') as stream:
        stream.write(f"\n\n## [V27B] Checked handoff {stamp.isoformat()}\n"
                     '| Job | File | SHA256 | Empty→ask | Read-only | Write proxy | T4>27.5 | Timeout50 | A152 basis/delta | Checker | Public score |\n'
                     '|---|---|---|---:|---:|---:|---:|---:|---|---|---|\n'
                     f"| [V27B] {job} | {relative} | {review['sha256']} | {counts['empty_then_ask']} | "
                     f"{counts['read_only_stops']} | {counts['spurious_write_proxy']} | "
                     f"{entry['t4_slow']} | {entry['timeouts50']} | {a152['status']} {a152['delta']} | "
                     f"GO ({entry['checker']}) | Unscored; not charged |\n"
                     'Public handoff follows v27.9 section P. Timing is recorded only as a ship gate. '
                     'No portal submission or score is inferred.\n')
    readme = out / 'README.md'
    if not readme.exists():
        readme.write_text('# Additional v27.9 checked public files\n\nSubmission and scoring are performed by the user. '
                          'None is charged until the user reports submission or score.\n\n')
    with readme.open('a') as stream:
        stream.write(f"- {args.filename}: SHA256 `{review['sha256']}`. {reason}. Checker `{entry['checker']}`.\n")
    now = BUS / 'V27B-NOW.md'
    lines = now.read_text().splitlines()
    lines[0] = stamp.isoformat() + ' v27.9 lane B ACTIVE'
    index = lines.index('## Leaderboard')
    lines.insert(index, f"B3 handed {args.filename}; kit634/binding GO, {a152['status']} delta{a152['delta']}; "
                       f"timeout50={entry['timeouts50']},T4slow={entry['t4_slow']}; unscored, budget unchanged.")
    now.write_text('\n'.join(lines) + '\n')
    print(json.dumps({k: entry[k] for k in ('time', 'job', 'file', 'sha256', 'slot_charged')}))


if __name__ == '__main__':
    main()
