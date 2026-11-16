import datetime
import json
import os
from pathlib import Path
import sys

sys.path[:0] = ['scripts', 'src']
from v20_score_g1 import measure_panels
from lifemate.data import read_jsonl

bus = Path('outputs/handoff/v22')
for job, checkpoint, sources, alpha in [
    ('v21-c2-c1178-a152-01', 'C2-c1178', 1178, 1),
    ('v21-c2-c960-a070-a152-01', 'C2-c960', 960, .7),
]:
    output = bus / (job + '.score.json')
    if output.exists():
        continue
    collected = Path('outputs/kaggle') / job / 'collected'
    if not (collected / 'collection.json').exists():
        continue
    result = measure_panels(collected, 'outputs/handoff/v20/g1-evaluation-input-02', Path(os.environ['LIFEMATE_DATA_ROOT']), collected / 'g1-spec.json', ('A152',))
    panel = result['panels']['A152']
    assert panel['complete']
    result.update(job=job, checkpoint=checkpoint, watchdog=30, asr='ASR2')
    output.write_text(json.dumps(result, indent=2) + '\n')
    line = {'session': 'A', 'time': datetime.datetime.now().astimezone().isoformat(), 'checkpoint': checkpoint, 'arm': 'v21-C2', 'sources_seen': sources, 'metric': 'A152@30', 'value': panel['score'], 'timeouts': panel['timeouts'], 'empty': sum(not r['tool_calls'] for r in read_jsonl(collected / 'A152.jsonl')), 'asr': 'ASR2', 'watchdog': 30, 'job': job, 'alpha': alpha, 'inherited_v21': True}
    (bus / 'RESULTS.jsonl').open('a').write(json.dumps(line) + '\n')
    print(json.dumps(line), flush=True)
