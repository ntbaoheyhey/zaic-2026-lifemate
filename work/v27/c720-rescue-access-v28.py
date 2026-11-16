"""Read exact private qualification inputs through A accounts; never change access."""
import argparse
import json
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from c720_export_contract_v279 import BASE, BUS, ROOT, evidence, load, sha

sys.path[:0] = [str(ROOT / p) for p in ('scripts', 'src', 'outputs/handoff/v22/A/g1/operations-source-v1',
    'outputs/kaggle/group-sharing-20261105-01', '.worktrees/lb/work/v27lb')]
from output_metadata import fetch_metadata, session_files
from share_records import metadata
from v25_collect import authenticate

work = BASE / 'qualification-rescue-v28'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--resume-after-B-grant', action='store_true')
args = parser.parse_args()
receipt = load(work / 'receipt.json')
exported, terminal, pins = evidence()
out = ROOT / 'work/v27/c720-rescue-access-v28'
if args.resume_after_B_grant:
    repair = ROOT / '.worktrees/lb/work/v27lb/exports/v27lb-g1d-c720-merge-01/lane-a-access-r01/scoped-repair/applied.private.json'
    grant = load(repair)
    assert grant['IAM_mutations'] == 1 and out.exists()
    assert not (out / 'resume-after-B-grant.json').exists()
    (out / 'resume-after-B-grant.json').write_text(json.dumps({'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'grant_sha256': sha(repair)}) + '\n')
    rows = load(out / 'verified.json')
else:
    assert not out.exists()
    out.mkdir()
    rows = []
for item in receipt['jobs']:
    account = item['account']
    assert account in load(BUS / 'LANES.json')['lanes']['M']['accounts']
    api = authenticate(ROOT, account)
    for kind, refs in [('datasets', receipt['datasets']), ('kernels', receipt['kernels'])]:
        for index, ref in enumerate(refs):
            prior = [row for row in rows if (row['account'], row['kind'], row['source_index']) == (account, kind, index)]
            if prior:
                assert len(prior) == 1 and prior[0]['access'] == 'PASS'
                if kind == 'kernels':
                    assert sha(out / account / 'release/release.json') == pins['release_sha256']
                continue
            with api.build_kaggle_client() as client:
                actual = metadata(client, {'kind': kind, 'ref': ref})
            assert actual['isPrivate'] and actual['currentVersionNumber'] == 1
            if kind == 'datasets':
                assert [v['versionNumber'] for v in actual['versions']] == [1]
            else:
                urls = session_files(api, ref + '/1')
                name = 'release/release.json'
                path = out / account / name
                expected = terminal['remote_files_bytes'][name]
                fetch_metadata(urls[name], path, expected)
                assert sha(path) == pins['release_sha256']
            row = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'account': account,
                'kind': kind, 'source_index': index, 'private': True, 'version': 1, 'access': 'PASS',
                'scoped_viewer_added': False}
            rows.append(row)
            (out / 'verified.json').write_text(json.dumps(rows, indent=2) + '\n')
            print(json.dumps(row), flush=True)
complete = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'status': 'FIVE_ACCOUNTS_EXACT_INPUT_READS_VERIFIED', 'preparation_receipt_sha256': sha(work / 'receipt.json'),
    'rows': rows, 'GPU_jobs_started': False, 'B_mutations': False}
(out / 'complete.json').write_text(json.dumps(complete, indent=2) + '\n')
