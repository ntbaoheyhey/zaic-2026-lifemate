import collections
import json
from datetime import datetime, timezone
from pathlib import Path

from autopilot_state import atomic_write, now
from cuda_latency import digest

base = Path('outputs/v11-p')
plan = Path('research/lifemate/v11-p-research40-plan.json')
score_path = base / 'v11-p-main-mmrquota-audio152-01.score.json'
score = json.loads(score_path.read_text())
prior_path = base / 'research38-mmr-audio-value-overlap-01.json'
prior = json.loads(prior_path.read_text())
assert prior['score_sha256'] == digest(score_path)
pred = Path(score['candidate'])
assert digest(pred) == score['prediction_sha256']['candidate']
assert digest(pred.with_suffix('.run.json')) == score['run_sha256']['candidate']
run = json.loads(pred.with_suffix('.run.json').read_text())
assert run['status'] == 'complete' and run['samples'] == 152
details_path = prior_path.with_suffix('.details.json')
rows = json.loads(details_path.read_text())['records']
assert len(rows) == prior['string_mismatches'] == 41
times = [r for r in rows if r['hhmm'] is not None]
assert len(times) == prior['iso_time_fields'] == 9
cases = []
for row in times:
    assert row['key'] in {'time', 'start', 'end'}
    case = {k: row[k] for k in ('id', 'call_index', 'key', 'tool')}
    predicted = datetime.fromisoformat(row['value'])
    try:
        gold = datetime.fromisoformat(row['gold'])
    except (TypeError, ValueError):
        case['category'] = 'gold-not-parseable-iso'
    else:
        if predicted.tzinfo is None or gold.tzinfo is None:
            case.update(category='naive-instant-not-comparable',
                        wall_clock_equal=predicted.replace(tzinfo=None) == gold.replace(tzinfo=None))
        else:
            seconds = (predicted.astimezone(timezone.utc) - gold.astimezone(timezone.utc)).total_seconds()
            case.update(category='same-instant' if seconds == 0 else 'different-instant',
                        delta_seconds=seconds,
                        date_equal=predicted.date() == gold.date(),
                        clock_equal=predicted.time() == gold.time(),
                        offset_equal=predicted.utcoffset() == gold.utcoffset())
    cases.append(case)
summary = {'time': now(), 'plan_sha256': digest(plan), 'prior_sha256': digest(prior_path),
           'details_sha256': digest(details_path), 'score_sha256': digest(score_path),
           'samples': len({r['id'] for r in cases}), 'fields': len(cases),
           'categories': dict(collections.Counter(c['category'] for c in cases)),
           'same_offset': sum(c.get('offset_equal', False) for c in cases),
           'same_local_date': sum(c.get('date_equal', False) for c in cases),
           'same_clock': sum(c.get('clock_equal', False) for c in cases),
           'by_field': dict(collections.Counter(c['key'] for c in cases)),
           'source_verification': str(base / 'research40-source-verification-01.json'),
           'limitations': ['Nine preselected ISO-like fields only; eight ambiguous call alignments remain excluded.',
                          'Timestamp equivalence does not establish which input/context caused the error.',
                          'No canonicalization, ToolEnv replay, candidate or quality-gain claim.']}
out = base / 'research40-time-equivalence-01.json'
assert not out.exists() and not out.with_suffix('.details.json').exists()
atomic_write(out, summary)
atomic_write(out.with_suffix('.details.json'), cases)
print(json.dumps(summary))
