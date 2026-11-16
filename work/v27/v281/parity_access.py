"""Read exact private parity inputs as the target account, then independently again."""
import json
import sys
from common import ROOT, HERE, job, load, sha, write, now
from parity_contract import checked_plan, plan_check_path
sys.path[:0] = [str(ROOT / 'outputs/handoff/v22/A/g1/operations-source-v1'),
                str(ROOT / 'outputs/kaggle/group-sharing-20261105-01')]
from v25_collect import authenticate
from share_records import metadata
from output_metadata import fetch_metadata, session_files


def run(key, name, checker=False):
    work, dest, receipt, plan, review = checked_plan(key, name)
    prepared = load(work / 'source-receipt.json')
    out = dest / ('access-checker' if checker else 'access-producer')
    assert not out.exists(), 'Keep earlier access evidence'
    if checker:
        prior = load(dest / 'access-producer/access.json')
        assert prior['status'] == 'READABLE_AWAIT_CHECKER' and prior['account'] == receipt['account']
    out.mkdir(parents=True)
    api = authenticate(ROOT, receipt['account'])
    terminal = load(HERE / 'exports' / job(key, 'merge') / 'collected/terminal.json')
    rows = []
    for kind, refs in [('datasets', prepared['datasets']), ('kernels', prepared['kernels'])]:
        for index, ref in enumerate(refs):
            with api.build_kaggle_client() as client:
                actual = metadata(client, {'kind': kind, 'ref': ref})
            assert actual['isPrivate'] and actual['currentVersionNumber'] == 1
            if kind == 'datasets':
                assert [v['versionNumber'] for v in actual['versions']] == [1]
            else:
                urls = session_files(api, ref + '/1')
                rel = 'release/release.json'
                fetch_metadata(urls[rel], out / rel, terminal['remote_files_bytes'][rel])
                assert sha(out / rel) == prepared['export_release_sha256']
            rows.append({'kind': kind, 'index': index, 'private': True, 'version': 1})
    report = {'time': now().isoformat(), 'job': name, 'account': receipt['account'],
        'status': 'GO' if checker else 'READABLE_AWAIT_CHECKER', 'verdict': 'GO' if checker else 'AWAIT_CHECKER',
        'rows': rows, 'separate_checker': checker, 'plan_checker_sha256': sha(plan_check_path(name)),
        'export_release_sha256': prepared['export_release_sha256'], 'IAM_mutations': 0,
        'weights_downloaded': False, 'scope': 'Private inputs readable by target account; no admission approval'}
    write(out / 'access.json', report)
    print(json.dumps({'job': name, 'account': receipt['account'], 'verdict': report['verdict']}))


if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2], len(sys.argv) > 3 and sys.argv[3] == '--checker')
