"""Verify requested A recipients can read the exact private B export, without grants."""
import argparse
import copy
import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).parent
sys.path[:0] = [str(ROOT / p) for p in (
    'scripts', 'src', 'outputs/handoff/v22/A/g1/operations-source-v1',
    'outputs/kaggle/group-sharing-20261105-01')]
from kagglesdk.security.types.iam_service import GetIamPolicyRequest
from output_metadata import content_length, fetch_metadata, session_files
from share_records import metadata, principals
from v25_collect import authenticate

from lifemate.run_io import atomic_json

BUS = ROOT / 'outputs/handoff/v22'
JOB = 'v27lb-g1d-c720-merge-01'
ACCOUNTS = ('acc4', 'acc12', 'acc6', 'acc19', 'acc14')
WORK = HERE / 'exports' / JOB
OUT = WORK / 'lane-a-access-r01'
RECEIPT = BUS / 'C' / ('v27C-' + JOB + '-lane-a-access.json')
EXPORT = BUS / 'C' / ('v27C-' + JOB + '-export-metadata.json')
EXPORT_SHA = '1edb5fe7bb8650461825e8835159789df27bcbab097dee9dd9909fed40aa0fbe'
MANIFEST = 'release/release.json'
CAP = 1024 * 1024
os.umask(0o077)
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()


def require(value, message):
    if not value:
        raise ValueError(message)


def check_metadata(value, resource_id):
    require(value.get('isPrivate') is True, 'Export must remain private')
    require(type(value.get('currentVersionNumber')) is int
            and value['currentVersionNumber'] == 1, 'Require exact version1')
    require(value.get('id') == resource_id and bool(resource_id), 'Resource identity changed')


def check_policy(policy, owner):
    require(policy['owner']['user']['avatar']['userName'] == owner, 'Wrong owner')
    require(any(m.get('group', {}).get('id') == 5572999
                for b in policy.get('bindings', []) if b['role'] == 'CANONICAL_ROLE_EDITOR'
                for m in b.get('members', [])), 'Organizer sharing missing')


def gates():
    lanes, proposal = load(BUS / 'LANES.json'), load(BUS / 'LB2A.json')
    request = load(BUS / 'A2LB.json')['rolling_export_access_request']
    require('acc21' in lanes['lanes']['B']['accounts'], 'Export owner is not lane B')
    require(set(ACCOUNTS) <= set(lanes['lanes']['A']['accounts']), 'Recipients not A-owned')
    require(request['A_accounts'] == list(ACCOUNTS), 'Requested recipients changed')
    require(request['export_job'] == proposal['export_job'] == JOB, 'Wrong export')
    require(request['kernel'] == proposal['export_kernel'], 'Wrong kernel request')
    require(proposal['export_account'] == 'acc21' and proposal['export_status'] == 'GO',
            'Checked B-owned export required')
    require(sha(EXPORT) == EXPORT_SHA == proposal['export_receipt_sha256'], 'Export pin changed')
    review, terminal = load(EXPORT), load(WORK / 'collected/terminal.json')
    require(review['verdict'] == 'GO' and review['job'] == JOB, 'Export result not GO')
    require(sha(WORK / 'collected/terminal.json') == review['terminal_sha256'], 'Terminal changed')
    require(terminal['notebook_version'] == 1 and terminal['remote_status'] == 'COMPLETE',
            'Version1 must be complete')
    require(terminal['kernel_slug'] == request['kernel'], 'Wrong terminal kernel')
    require(sha(WORK / 'collected' / MANIFEST) == review['release_sha256'], 'Manifest changed')
    return request, review, terminal


def produce(resume=False):
    request, review, terminal = gates()
    kernel = request['kernel']
    if resume:
        require(load(OUT / 'failure-produce.json')['http_status'] == 403, 'Require diagnosed403')
        require(load(OUT / 'request.json') == request, 'Request changed')
        require(not (OUT / 'resume-attempt.json').exists(), 'Only one corrected resume')
        owner_meta = load(OUT / 'owner.private.json')['metadata']
        check_repair(owner_meta['id'], kernel)
        atomic_json(OUT / 'resume-attempt.json', {'time': now(),
                    'repair_sha256': sha(OUT / 'scoped-repair/applied.private.json')})
    else:
        require(not OUT.exists(), 'Preserve prior access attempt; diagnose before retry')
        OUT.mkdir()
        atomic_json(OUT / 'request.json', request)
        api = authenticate(ROOT, 'acc21')
        status = str(api.kernels_status(kernel).status).split('.')[-1]
        require(status == 'COMPLETE', 'Export no longer complete')
        with api.build_kaggle_client() as client:
            owner_meta = metadata(client, {'kind': 'kernels', 'ref': kernel})
            check_metadata(owner_meta, owner_meta['id'])
            policy = client.security.iam_client.get_iam_policy(GetIamPolicyRequest.from_dict({
                'resourceId': {'type': 'KAGGLE_RESOURCE_TYPE_KERNELS', 'id': owner_meta['id']}
            })).to_dict()
        check_policy(policy, kernel.split('/')[0])
        atomic_json(OUT / 'owner.private.json', {'time': now(), 'account': 'acc21', 'kernel': kernel,
                                              'status': status, 'metadata': owner_meta, 'policy': policy})
    for account in ACCOUNTS:
        if resume and (OUT / account / 'observation.private.json').exists():
            previous = load(OUT / account / 'observation.private.json')
            require(previous['account'] == account and previous['kernel'] == kernel, 'Prior identity changed')
            check_metadata(previous['metadata'], owner_meta['id'])
            require(sha(OUT / account / MANIFEST) == review['release_sha256'], 'Prior manifest changed')
            print(json.dumps({'account': account, 'preserved_exact_manifest': True}), flush=True)
            continue
        api = authenticate(ROOT, account)
        with api.build_kaggle_client() as client:
            actual = metadata(client, {'kind': 'kernels', 'ref': kernel})
        check_metadata(actual, owner_meta['id'])
        urls = session_files(api, kernel + '/1')
        require(MANIFEST in urls, 'Exact release manifest absent')
        size = content_length(urls[MANIFEST])
        require(size == terminal['remote_files_bytes'][MANIFEST] and 0 < size <= CAP,
                'Manifest size mismatch or over cap')
        target = OUT / account / MANIFEST
        fetch_metadata(urls[MANIFEST], target, size, cap=CAP)
        require(sha(target) == review['release_sha256'], 'Recipient read a different manifest')
        atomic_json(OUT / account / 'observation.private.json', {
            'time': now(), 'account': account, 'kernel': kernel, 'version': 1,
            'metadata': actual, 'manifest_bytes': size, 'output_names': sorted(urls),
            'weights_downloaded': False, 'IAM_mutations': 0, 'GPU_jobs_started': False})
        print(json.dumps({'account': account, 'exact_manifest_read': 'PASS'}), flush=True)
    atomic_json(OUT / 'produced.json', {'time': now(), 'status': 'PRODUCED_AWAIT_CHECKER',
                                      'accounts': list(ACCOUNTS), 'export_receipt_sha256': EXPORT_SHA})


def check_repair(resource_id, kernel):
    folder = OUT / 'scoped-repair'
    saved, applied = load(folder / 'plan.private.json'), load(folder / 'applied.private.json')
    require(saved['source_account'] == 'acc21' and saved['kernel'] == kernel and saved['version'] == 1,
            'Wrong repair resource')
    require(saved['resource'] == {'type': 'KAGGLE_RESOURCE_TYPE_KERNELS', 'id': resource_id},
            'Wrong IAM resource')
    require(applied['plan_sha256'] == sha(folder / 'plan.private.json'), 'Repair plan pin changed')
    require(load(folder / 'attempt.private.json')['plan_sha256'] == applied['plan_sha256'], 'Wrong attempt')
    require(saved['before'] == applied['before'], 'Repair baseline changed')
    require(applied['before']['owner'] == applied['after']['owner'], 'Owner changed')
    check_metadata(saved['metadata_before'], resource_id)
    check_metadata(applied['metadata_after'], resource_id)
    check_policy(applied['before'], kernel.split('/')[0])
    check_policy(applied['after'], kernel.split('/')[0])
    expected = set()
    for target in saved['missing']:
        require(target['account'] in ACCOUNTS, 'Unrequested recipient')
        diagnosis = load(folder / (target['account'] + '-diagnosis.private.json'))
        require(diagnosis['account'] == target['account'] and diagnosis['user_id'] == target['user_id']
                and diagnosis['read'] == 'HTTP403', 'Grant lacks raw403 diagnosis')
        expected.add(('CANONICAL_ROLE_VIEWER', 'user', str(target['user_id'])))
    before, after = principals(applied['before']), principals(applied['after'])
    require(before <= after and after - before == expected, 'IAM grant exceeded requested viewers')
    require(applied['IAM_mutations'] == int(bool(expected)), 'Mutation count mismatch')
    return applied['IAM_mutations']


def check():
    request, review, terminal = gates()
    require(not RECEIPT.exists(), 'Preserve completed independent access review')
    require(load(OUT / 'request.json') == request, 'Access request changed')
    owner = load(OUT / 'owner.private.json')
    require(owner['account'] == 'acc21' and owner['status'] == 'COMPLETE'
            and owner['kernel'] == request['kernel'], 'Wrong raw owner evidence')
    resource_id = owner['metadata']['id']
    check_metadata(owner['metadata'], resource_id)
    check_policy(owner['policy'], request['kernel'].split('/')[0])
    raw_pins = {'request.json': sha(OUT / 'request.json'),
                'owner.private.json': sha(OUT / 'owner.private.json')}
    mutations = 0
    if (OUT / 'scoped-repair').exists():
        mutations = check_repair(resource_id, request['kernel'])
        for p in (OUT / 'scoped-repair').glob('*.json'):
            raw_pins[str(p.relative_to(OUT))] = sha(p)
        require(load(OUT / 'resume-attempt.json')['repair_sha256']
                == sha(OUT / 'scoped-repair/applied.private.json'), 'Resume repair pin changed')
        raw_pins['resume-attempt.json'] = sha(OUT / 'resume-attempt.json')
        raw_pins['failure-produce.json'] = sha(OUT / 'failure-produce.json')
    for account in ACCOUNTS:
        raw = load(OUT / account / 'observation.private.json')
        require(raw['account'] == account and raw['kernel'] == request['kernel']
                and raw['version'] == 1, 'Recipient evidence mismatch')
        check_metadata(raw['metadata'], resource_id)
        require(raw['weights_downloaded'] is False and raw['IAM_mutations'] == 0
                and raw['GPU_jobs_started'] is False, 'Unexpected remote operation')
        require(MANIFEST in raw['output_names'], 'Manifest missing from output listing')
        path = OUT / account / MANIFEST
        require(0 < path.stat().st_size <= CAP, 'Manifest over local cap')
        require(path.stat().st_size == raw['manifest_bytes']
                == terminal['remote_files_bytes'][MANIFEST], 'Raw length mismatch')
        require(sha(path) == review['release_sha256'], 'Raw manifest hash mismatch')
        require(load(path) == load(WORK / 'collected' / MANIFEST), 'Raw manifest differs')
        for p in (OUT / account / 'observation.private.json', path):
            raw_pins[str(p.relative_to(OUT))] = sha(p)
    atomic_json(RECEIPT, {'time': now(), 'job': JOB, 'verdict': 'GO', 'accounts': list(ACCOUNTS),
        'kernel': request['kernel'], 'version': 1, 'export_receipt_sha256': EXPORT_SHA,
        'release_sha256': review['release_sha256'], 'raw_root': str(OUT.relative_to(ROOT)),
        'raw_sha256': raw_pins, 'checker_source_sha256': sha(__file__),
        'producer_metrics_read': False, 'separate_checker': True, 'IAM_mutations': mutations,
        'weights_downloaded': False, 'GPU_jobs_started': False,
        'scope': 'Five requested A accounts read exact private version1 release manifest; '
                 'A must independently check mounted input access before launch. No parity/image approval.'})
    print(json.dumps({'verdict': 'GO', 'accounts': len(ACCOUNTS), 'IAM_mutations': mutations}))


def smoke():
    good = {'id': 7, 'isPrivate': True, 'currentVersionNumber': 1}
    check_metadata(good, 7)
    cases = [dict(good, isPrivate=False), dict(good, currentVersionNumber=2),
             dict(good, currentVersionNumber=True), dict(good, id=8)]
    for value in cases:
        try:
            check_metadata(value, 7)
        except ValueError:
            continue
        raise AssertionError('Invalid metadata accepted')
    policy = {'owner': {'user': {'avatar': {'userName': 'owner'}}}, 'bindings': [
        {'role': 'CANONICAL_ROLE_EDITOR', 'members': [{'group': {'id': 5572999}}]}]}
    check_policy(policy, 'owner')
    for value, owner in [(copy.deepcopy(policy), 'wrong'), (dict(policy, bindings=[]), 'owner')]:
        try:
            check_policy(value, owner)
        except ValueError:
            continue
        raise AssertionError('Invalid policy accepted')
    gates()
    print(json.dumps({'CPU_boundary_checks': 6, 'current_export_gates': 'PASS', 'network_calls': 0}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('smoke', 'produce', 'resume', 'check'))
    args = parser.parse_args()
    try:
        if args.mode == 'resume':
            produce(resume=True)
        else:
            {'smoke': smoke, 'produce': produce, 'check': check}[args.mode]()
    except Exception as error:  # noqa: BLE001 -- keep provider URLs and identities out of stdout
        safe = {'time': now(), 'mode': args.mode, 'error_type': type(error).__name__,
                'http_status': getattr(getattr(error, 'response', None), 'status_code', None)}
        if OUT.exists():
            atomic_json(OUT / ('failure-' + args.mode + '.json'), safe)
        raise RuntimeError(json.dumps(safe)) from None
