"""Snapshot exact version1 private export resources for portable reproduction."""
import sys
from common import ROOT, HERE, job, load, write, now
sys.path[:0] = [str(ROOT / 'outputs/handoff/v22/A/g1/operations-source-v1'), str(ROOT / 'outputs/kaggle/group-sharing-20261105-01')]
from v25_collect import authenticate
from share_records import metadata
key = sys.argv[1]; assert key in ('s81','s82','s83')
remote = HERE / 'exports' / job(key, 'merge')
terminal = load(remote / 'collected/terminal.json'); pre = load(remote / 'preflight.json')
assert terminal['remote_status'] == 'COMPLETE' and terminal['notebook_version'] == 1
api = authenticate(ROOT, terminal['account'])
with api.build_kaggle_client() as client:
    own = metadata(client, {'kind':'kernels','ref':terminal['kernel_slug']})
    assert own['isPrivate'] and own['currentVersionNumber'] == 1
    resources = []
    for kind, refs in [('datasets',pre['datasets']),('kernels',pre['kernels'])]:
        for ref in refs:
            detail = metadata(client, {'kind':kind,'ref':ref})
            assert detail['isPrivate'] and detail['currentVersionNumber'] == 1
            if kind == 'datasets': assert [v['versionNumber'] for v in detail['versions']] == [1]
            resources.append({'kind':kind,'ref':ref,'metadata':detail})
write(HERE / 'dossier-resources' / (key + '.json'), {'time':now().isoformat(), 'candidate':key,
    'observing_account':terminal['account'], 'kernel':own, 'resources':resources, 'mutations':False})
print(key, 'private version1 resources observed', len(resources))
