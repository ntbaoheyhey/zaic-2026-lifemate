"""Read every retained P50p0 log line/trace; diagnostic only, never a ship gate."""
import json
from collections import Counter
from common import ROOT, HERE, load, sha, write, now

job = 'v27b-s82-p50-p0-01'
out = ROOT / 'outputs/kaggle' / job / 'collected'
collection = load(out / 'collection.json')
review = load(ROOT / f'outputs/handoff/v22/C/v27C-{job}-raw-v281.json')
assert review['separate_checker'] and review['collection_sha256'] == sha(out / 'collection.json')
for name, pin in collection['files_sha256'].items():
    assert sha(out / name) == pin
events, text_lines = [], []
lines = (out / 'predict.log').read_text().splitlines()
for line in lines:
    try:
        value = json.loads(line)
    except json.JSONDecodeError:
        text_lines.append(line)
    else:
        events.append(value)
traces = [json.loads(line) for line in (out / 'submission.traces.jsonl').read_text().splitlines()]
assert len(traces) == 317
lost = [t for t in traces if t.get('stop_reason') == 'model_unavailable']
hard = [t for t in traces if t.get('watchdog_fired') or t.get('stop_reason') == 'hard_timeout']
differences = review['p50']['differences']
lost_ids = {t['id'] for t in lost}
record = {
    'time': now().isoformat(), 'job': job, 'scope': 'diagnostic only; full parity remains pending',
    'all_log_lines_read': len(lines), 'json_events': len(events), 'non_json_lines': len(text_lines),
    'non_json_warning_counts': dict(Counter(s for s in text_lines if s.startswith('[transformers]'))),
    'other_log_lines': [s for s in text_lines if not s.startswith('[transformers]')],
    'hard_timeouts': [{'id': t['id'], 'stop_reason': t.get('stop_reason'), 'elapsed_seconds': t['elapsed_seconds']} for t in hard],
    'worker_restart_events': [e for e in events if 'worker_restart' in e],
    'model_start_error_counts': dict(Counter(str(e) for e in events if 'model_start_error' in e)),
    'trace_stop_reason_counts': dict(Counter(t.get('stop_reason') for t in traces)),
    'model_unavailable': len(lost), 'model_unavailable_first': lost[0]['id'] if lost else None,
    'model_unavailable_last': lost[-1]['id'] if lost else None,
    'identical': review['p50']['identical'], 'differences': len(differences),
    'differences_in_lost_tail': sum(d['id'] in lost_ids for d in differences),
    'differences_outside_lost_tail': [d for d in differences if d['id'] not in lost_ids],
    'collection_sha256': sha(out / 'collection.json'), 'raw_checker_sha256': sha(ROOT / f'outputs/handoff/v22/C/v27C-{job}-raw-v281.json'),
}
target = HERE / 's82-p50p0-diagnosis.json'
assert not target.exists()
write(target, record)
print(json.dumps({k: v for k, v in record.items() if k not in {'non_json_warning_counts', 'other_log_lines'}}, indent=2))
