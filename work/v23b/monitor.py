import datetime
import json
import os
import re
import signal
import sys
from pathlib import Path

mapping = json.loads(Path('../../kaggle/accounts.local.json').read_text())
claims = json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
class SnapshotEnd(BaseException):
    pass
def timeout(*_):
    raise SnapshotEnd('Bounded log snapshot')
signal.signal(signal.SIGALRM, timeout)
only_job = sys.argv[sys.argv.index('--job')+1] if '--job' in sys.argv else None
for claim in claims:
    if only_job and claim['job'] != only_job:
        continue
    if claim.get('session') not in {'V22B','V23B'} or claim['status'] not in {'running','claimed'}:
        continue
    folder = Path(mapping[claim['account']]).expanduser()
    os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
    os.environ['KAGGLE_API_TOKEN'] = (folder/'access_token').read_text().strip()
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi()
    api.authenticate()
    status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    verified = datetime.datetime.now().astimezone()
    print(json.dumps({'time':verified.isoformat(), 'account':claim['account'], 'job':claim['job'], 'status':status}), flush=True)
    sys.path.insert(0, 'scripts')
    from kaggle_claims import edit_claims
    with edit_claims(handoff='outputs/handoff/v22/B-NOW.md') as document:
        current = next(c for c in document['claims'] if c['job'] == claim['job'])
        if current['session'] in {'V22B','V23B'} and current['status'] in {'running', 'claimed'}:
            current.update(last_verified_at=verified.isoformat(), last_remote_status=status,
                           next_status_after=(verified+datetime.timedelta(minutes=15)).isoformat())
    if '--logs' not in sys.argv:
        continue
    rows = []
    signal.alarm(8)
    stream = api.kernels_logs_stream(claim['kernel_slug']+'/1')
    try:
        for row in stream:
            rows.append(row)
    except SnapshotEnd:
        pass
    finally:
        signal.alarm(0)
        stream.close()
    if rows:
        log = ''.join(row.get('data','') for row in rows)
        Path('work/v23b/'+claim['job']+'-live.log').write_text(log)
        fields = {}
        for hit in re.finditer(r'(W-PM|W-T|W-PL|W-L3|Q-X|fold0|fold1|final-six|final) (smoke|progress|best|complete)[.]json ', log):
            try:
                fields[hit[1]+' '+hit[2]] = json.JSONDecoder().raw_decode(log[hit.end():])[0]
            except ValueError:
                pass
        if fields:
            Path('work/v23b/'+claim['job']+'-fields.json').write_text(json.dumps(fields,indent=2)+'\n')
            keys={'passed','epoch','step','cer','clips','empty','elapsed','skipped','gradient_coverage','peak_gib','decode_seconds_per_sample'}
            print(json.dumps({name:{k:v for k,v in value.items() if k in keys} for name,value in fields.items()}),flush=True)
        else:
            print(re.sub(r'https?://\S+', '[URL redacted]', log[-2000:]),flush=True)

