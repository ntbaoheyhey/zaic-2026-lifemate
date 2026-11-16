"""Independently verify one ready A account before its single c720 launch."""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / 'work/v27'))
from c720_export_contract_v279 import BASE, BUS, ROOT, evidence, load, sha

sys.path[:0] = [str(ROOT / p) for p in ('scripts', 'src', 'outputs/handoff/v22/A/g1/operations-source-v1',
    'outputs/kaggle/group-sharing-20261105-01', '.worktrees/lb/work/v27lb')]
from output_metadata import fetch_metadata, session_files
from share_records import metadata
from v25_collect import authenticate

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('account')
account = parser.parse_args().account
work = BASE / 'qualification-rescue-v28'
prepared = load(work / 'receipt.json')
assert account in {row['account'] for row in prepared['jobs']}
assert account in load(BUS / 'LANES.json')['lanes']['M']['accounts']
producer_root = ROOT / 'work/v27/c720-rescue-access-v28'
rows = [row for row in load(producer_root / 'verified.json') if row['account'] == account]
expected = {('datasets', i) for i in range(len(prepared['datasets']))} | {('kernels', 0)}
assert {(row['kind'], row['source_index']) for row in rows} == expected, 'Producer access still incomplete'
assert all(row['access'] == 'PASS' and row['private'] and row['version'] == 1 for row in rows)
_, terminal, pins = evidence()
assert sha(producer_root / account / 'release/release.json') == pins['release_sha256']
out = producer_root / 'checker' / account
assert not out.exists()
out.mkdir(parents=True)
api = authenticate(ROOT, account)
checked = []
for kind, refs in [('datasets', prepared['datasets']), ('kernels', prepared['kernels'])]:
    for index, ref in enumerate(refs):
        with api.build_kaggle_client() as client:
            detail = metadata(client, {'kind': kind, 'ref': ref})
        assert detail['isPrivate'] and detail['currentVersionNumber'] == 1
        if kind == 'datasets':
            assert [row['versionNumber'] for row in detail['versions']] == [1]
        else:
            urls = session_files(api, ref + '/1')
            name = 'release/release.json'
            fetch_metadata(urls[name], out / name, terminal['remote_files_bytes'][name])
            assert sha(out / name) == pins['release_sha256']
        checked.append({'kind': kind, 'index': index, 'private': True, 'version': 1})
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
    'separate_checker': True, 'account': account, 'rows': checked,
    'preparation_receipt_sha256': sha(work / 'receipt.json'), 'export_release_sha256': pins['release_sha256'],
    'B_mutations': False, 'scope': 'Private version1 mounted inputs for this account only; fresh full admission required.'}
(out / 'access-check.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
