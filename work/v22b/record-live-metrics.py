"""Append unseen live ASR metrics; immutable checkpoint scores follow collection."""
import datetime
import json
import re
from pathlib import Path

bus = Path('outputs/handoff/v22')
target = bus / 'RESULTS.jsonl'
records = [json.loads(line) for line in target.read_text().splitlines()]
keys = {(r.get('job'), r.get('model'), r.get('epoch'), r.get('metric')) for r in records}
now = datetime.datetime.now().astimezone().isoformat()
added = []
for path in Path('work/v22b').glob('v22b-asr-*-live.log'):
    log = path.read_text()
    job = path.name.removesuffix('-live.log')
    for hit in re.finditer(r'(W-PM|W-T|W-PL|W-L3|Q-X) best[.]json ', log):
        try:
            row = json.JSONDecoder().raw_decode(log[hit.end():])[0]
        except ValueError:
            continue
        key = (job, hit[1], row['epoch'], 'ASR_DEV_CER')
        if key in keys:
            continue
        keys.add(key)
        added.append({
            'session': 'B', 'time': now, 'model': hit[1],
            'recipe': row['optimizer'] + '; encoder+decoder; effective batch' + str(row['effective_batch']),
            'epoch': row['epoch'], 'metric': 'ASR_DEV_CER', 'value': row['cer'],
            'clips': row['clips'], 'job': job,
            'decode_seconds_per_clip': row['decode_seconds_per_clip'],
            'decode_seconds_per_sample': row['decode_seconds_per_sample'],
            'empty': row['empty'],
            'source': 'Live private notebook best.json; local slot scoring and checkpoint collection pending',
        })
with target.open('a') as handle:
    for record in added:
        handle.write(json.dumps(record) + '\n')
print(json.dumps({'new_measurements': [{k: row[k] for k in ('model', 'epoch', 'value')} for row in added]}))
