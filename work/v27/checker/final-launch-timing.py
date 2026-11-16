"""Read remote final-output timestamps and compare actual follow-up submissions."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

repo = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(repo / 'scripts'), str(repo / 'src'),
               str(repo / 'outputs/handoff/v22/A/g1/operations-source-v1')]
from v25_collect import authenticate
from lifemate.run_io import atomic_json

claims = json.loads((repo / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
rows = []
for letter in 'abd':
    job = f'v26a-g1{letter}-final-01'
    claim = next(c for c in claims if c['job'] == job)
    assert claim['status'] == 'done' and claim['last_remote_status'] == 'COMPLETE'
    api = authenticate(repo, claim['account'])
    token, seen, found, all_files = None, set(), [], []
    while True:
        page = api.kernels_list_files(claim['kernel_slug'] + '/1', page_size=100, page_token=token)
        for file in page.files:
            all_files.append(file.to_dict())
            if file.name in {'wall-result.json', 'training-finished.json'}:
                found.append(file.to_dict())
        token = page.next_page_token
        if not token:
            break
        assert token not in seen
        seen.add(token)
    atomic_json(repo / f'work/v27/final-wave/{letter}-remote-file-timestamps.json', all_files)
    assert len(found) == 2 and {f['name'] for f in found} == {'wall-result.json', 'training-finished.json'}
    row = {'job': job, 'remote_files': found, 'submissions': {}}
    for panel in ('public', 'a152'):
        measurement = next((c for c in claims if c['job'] == f'v26a-g1{letter}-final-{panel}-01'), None)
        if measurement:
            row['submissions'][panel] = measurement.get('submitted_at')
    rows.append(row)
    print(json.dumps(row), flush=True)
atomic_json(repo / 'work/v27/final-wave/remote-completion-timestamps.json',
            {'time': datetime.now(timezone.utc).isoformat(), 'rows': rows,
             'scope': 'Raw provider output timestamps; not yet a launch-SLA verdict.'})
