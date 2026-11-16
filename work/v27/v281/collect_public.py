"""Collect bounded evidence from checked B measurements without downloading weights."""
import argparse
import fcntl
import json
import re
import shutil
from concurrent.futures import ThreadPoolExecutor

from launch_public import BUS, HERE, ROOT, VIEW, load, now, sha
from common import REGISTRY,job as jobname,sealed_public,check_public
JOBS={k:jobname(k) for k in REGISTRY}

# isort: split
from kaggle_claims import edit_claims, observe_remote_status
from output_metadata import content_length, fetch_metadata, session_files
from contextlib import nullcontext as soup_installed
from share_records import metadata
from contextlib import nullcontext as transport_installed
def sealed_b(origin):
    key=next(k for k in REGISTRY if jobname(k)==origin.parent.name)
    return sealed_public(key)
from v25_collect import authenticate
from launch_public import current_review

from lifemate.run_io import atomic_json

TERMINAL = {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}
EVIDENCE = re.compile(r'(?:input-provenance|wall-result)\.json|install\.log|'
    r'p[01]/(?:public|A152)(?:\.(?:traces|run))?\.jsonl?|p[01]/(?:public|A152)\.log')


def list_files(api, kernel):
    token, seen, records = None, set(), {}
    while True:
        page = api.kernels_list_files(kernel, page_token=token, page_size=100)
        for item in page.files:
            assert item.name not in records
            records[item.name] = item.size
        token = page.next_page_token
        if not token:
            return records
        assert token not in seen
        seen.add(token)


def selection(files):
    selected = {}
    for name, size in files.items():
        if not EVIDENCE.fullmatch(name):
            continue
        if type(size) is not int or not 0 <= size <= 64 * 2**20:
            raise ValueError('Evidence exceeds the per-file limit')
        selected[name] = size
    if sum(selected.values()) > 256 * 2**20:
        raise ValueError('Evidence exceeds the collection byte budget')
    return selected


def identity(job):
    if job not in JOBS.values():
        raise ValueError('Only the two checked G1d/G1g pilot-pair measurements are supported')
    work = HERE / ('measurements-s81-account-r03' if job==jobname('s81') else 'measurements') / job
    pre = load(work / 'preflight.json')
    check = load(BUS / 'C' / ('v27C-' + job + ('-launch-plan-v281-account-r03.json' if job==jobname('s81') else '-launch-plan-v281.json')))
    assert check['verdict'] == 'GO' and check['preparation_sha256'] == sha(work / 'preflight.json')
    assert all(check[key] == value for key, value in pre.items())
    origin = VIEW / 'outputs/kaggle' / job / 'launch'
    plan, sealed, _ = sealed_b(origin)
    assert sha(origin / 'plan.local.json') == pre['plan_sha256']
    assert sha(origin / 'cpu-preflight.json') == pre['preflight_sha256']
    assert sha(origin / 'kernel/notebook.ipynb') == pre['notebook_sha256']
    with transport_installed(), soup_installed():
        current_review(VIEW, plan)
    claim = next(c for c in load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == job)
    assert claim['session'] == 'V27' and claim['notebook_version'] == 1
    assert claim['account'] == pre['account']
    assert claim['account'] in load(BUS / 'LANES.json')['lanes']['M']['accounts']
    push = load(work / 'launch/push-result.json')
    assert push['versionNumber'] == 1 and push['ref'].removeprefix('/code/') == claim['kernel_slug']
    assert not any(push.get(key) for key in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
    privacy = load(work / 'launch/privacy.json')
    assert all(privacy[key] is True for key in ('private', 'group_editor_verified', 'attachments_verified'))
    return work, plan, sealed, claim


def checked_terminal(out, claim):
    row = load(out / 'collection.json')
    assert row['job'] == claim['job'] and row['remote_status'] in TERMINAL
    assert row['kernel_slug'] == claim['kernel_slug'] and row['notebook_version'] == claim['notebook_version'] == 1
    assert row['weights_downloaded'] is False
    for name, pin in row['files_sha256'].items():
        path = (out / name).resolve()
        if not path.is_relative_to(out.resolve()) or sha(path) != pin:
            raise ValueError('Collected evidence changed or escaped its root')
    return row


def reconcile(claim, row):
    with edit_claims(ROOT / 'outputs/handoff/kaggle-claims.json', timeout=30,
                     handoff=str(BUS / 'V27-NOW.md')) as doc:
        current = next(c for c in doc['claims'] if c['job'] == claim['job'])
        assert all(current[key] == claim[key] for key in ('session', 'account', 'kernel_slug', 'notebook_version'))
        observe_remote_status(current, row['remote_status'], at=now())
        current.update(status='done' if row['remote_status'] == 'COMPLETE' else 'failed',
            collected_at=row['time'], quota_remaining_after=row['quota_remaining_after'])


def collect(job):
    work, plan, _, claim = identity(job)
    out = work / 'collected'
    out.mkdir(exist_ok=True)
    if (out / 'collection.json').exists():
        row = checked_terminal(out, claim)
        reconcile(claim, row)
        return {'job': job, 'status': 'ALREADY_COLLECTED', 'remote_status': row['remote_status']}
    api = authenticate(ROOT, claim['account'])
    status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    atomic_json(work / 'last-status.json', {'job': job, 'time': now().isoformat(), 'status': status})
    if status not in TERMINAL:
        return {'job': job, 'status': status, 'weights_downloaded': False}
    assert shutil.disk_usage(ROOT).free >= 95 * 2**30
    with api.build_kaggle_client() as client:
        detail = metadata(client, {'kind': 'kernels', 'ref': claim['kernel_slug']})
    requested = load(work / 'launch/kernel/kernel-metadata.json')
    assert detail['currentVersionNumber'] == 1 and detail['isPrivate'] and detail['enableGpu']
    assert set(detail['datasetDataSources']) == set(requested['dataset_sources'])
    assert set(detail['kernelDataSources']) == set(requested['kernel_sources'])
    assert 'NvidiaTeslaT4' in json.dumps(detail)
    atomic_json(out / 'remote-metadata-v1.json', detail)
    urls = session_files(api, claim['kernel_slug'] + '/1')
    names = sorted(name for name in urls if EVIDENCE.fullmatch(name))
    with ThreadPoolExecutor(max_workers=4) as executor:
        sizes = list(executor.map(content_length, (urls[name] for name in names)))
    files = dict(zip(names, sizes, strict=True))
    selected = selection(files)
    assert selected, 'No bounded evidence is available from this terminal job'
    paths = set()
    for name, size in selected.items():
        path = (out / name).resolve()
        assert path.is_relative_to(out.resolve())
        fetch_metadata(urls[name], path, size, cap=64 * 2**20)
        paths.add(path)
    for name, size in selected.items():
        assert (out / name).stat().st_size == size
    quota = api.quota_view().gpu_quota
    row = {'time': now().isoformat(), 'job': job, 'account': claim['account'],
        'session': 'V27', 'kernel_slug': claim['kernel_slug'], 'notebook_version': 1,
        'remote_status': status, 'weights_downloaded': False, 'GPU_result_GO': False,
        'plan_sha256': sha(VIEW / 'outputs/kaggle' / job / 'launch/plan.local.json'),
        'hard_wall_seconds': plan['hard_wall_seconds'], 'remote_files_bytes': files,
        'remote_file_paths': sorted(urls), 'signed_urls_stored': False,
        'remote_metadata_sha256': sha(out / 'remote-metadata-v1.json'),
        'quota_remaining_after': (quota.total_time_allowed-quota.time_used-quota.time_reserved).total_seconds()/3600,
        'files_sha256': {str(p.relative_to(out.resolve())): sha(p) for p in sorted(paths)},
        'collector_source_sha256': sha(__file__)}
    atomic_json(out / 'collection.json', row)
    checked_terminal(out, claim)
    reconcile(claim, row)
    return {'job': job, 'status': status, 'evidence_files': len(paths), 'weights_downloaded': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job', choices=sorted(JOBS.values()))
    args = parser.parse_args()
    with (identity(args.job)[0] / 'collect.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        print(json.dumps(collect(args.job)))
