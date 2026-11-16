"""Read a bounded live log snapshot for an already claimed v20 job."""
import datetime
import json
import os
from pathlib import Path
import signal
import sys

account = sys.argv[1]
assert account in {'acc15','acc11'}
claims = json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
claim = next(c for c in claims if c['account'] == account and c['session'] == 'V20' and c['status'] == 'running')
assert claim['job'].startswith('v20-')
folder = Path(json.loads(Path('kaggle/accounts.local.json').read_text())[account]).expanduser()
os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
from kaggle.api.kaggle_api_extended import KaggleApi
api = KaggleApi()
api.authenticate()
stamp = datetime.datetime.now().astimezone()
path = Path('work/v2010-live') / (account + '-stream-log-' + stamp.strftime('%H%M%S') + '.jsonl')
def deadline(*_):
    raise TimeoutError('bounded read completed')
signal.signal(signal.SIGALRM, deadline)
signal.alarm(25)
count = 0
last = None
reason = 'stream ended'
try:
    with path.open('x') as f:
        for row in api.kernels_logs_stream(claim['kernel_slug']):
            f.write(json.dumps(row) + '\n')
            f.flush()
            count += 1
            last = row.get('time')
except TimeoutError:
    reason = 'bounded read completed'
finally:
    signal.alarm(0)
print(json.dumps({'account': account, 'job': claim['job'], 'snapshot': str(path), 'events': count, 'last_log_seconds': last, 'reason': reason}))
