"""Collect and independently check B export metadata; never download weights."""
import argparse
import fcntl
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from common import ROOT,HERE,REGISTRY,job as jobname,runtime as soup_runtime
sys.path[:0] = [str(ROOT / p) for p in ('scripts', 'src',
    'outputs/handoff/v22/A/g1/operations-source-v1', '.worktrees/ship/scripts')]
from kaggle_claims import edit_claims, observe_remote_status
from output_metadata import content_length, fetch_metadata, session_files
from v24_release_collect import merge_contract
from v25_collect import authenticate

from lifemate.run_io import atomic_json

BUS = ROOT / 'outputs/handoff/v22'
NAMES = {'runtime.json', 'wall-result.json', 'merge-result.json', 'release/release.json',
         'release/package/models/llm/merge-receipt.json', 'install.log'}
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))


def metadata_selection(files):
    selected = {}
    for name, size in files.items():
        if name not in NAMES:
            continue
        if type(size) is not int or not 0 <= size <= 8 * 2**20:
            raise ValueError('Metadata file exceeds the small-file limit')
        selected[name] = size
    if sum(selected.values()) > 32 * 2**20:
        raise ValueError('Metadata collection exceeds its byte budget')
    return selected


def claim_for(job):
    item = next(c for c in load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == job)
    assert item['session'] == 'V27' and item['notebook_version'] == 1
    assert item['account'] in load(BUS / 'LANES.json')['lanes']['M']['accounts']
    assert item['account'] == load(HERE / 'exports' / job / 'preflight.json')['account']
    return item


def metadata(job):
    work = HERE / 'exports' / job
    out = work / 'collected'
    out.mkdir(exist_ok=True)
    item = claim_for(job)
    if (out / 'terminal.json').exists():
        print(json.dumps({'job': job, 'status': 'ALREADY_COLLECTED'}))
        return
    api = authenticate(ROOT, item['account'])
    status = str(api.kernels_status(item['kernel_slug']).status).split('.')[-1]
    atomic_json(work / 'last-status.json', {'time': now().isoformat(), 'job': job, 'status': status})
    if status not in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}:
        print(json.dumps({'job': job, 'status': status, 'weights_downloaded': False}))
        return
    privacy = load(work / 'launch/privacy.json')
    assert privacy['private'] and privacy['group_editor_verified']
    urls = session_files(api, item['kernel_slug'] + '/1')
    assert NAMES - {'install.log'} <= urls.keys(), 'Export evidence is incomplete'
    names = sorted(name for name in urls if name in NAMES or name.startswith('release/package/models/'))
    with ThreadPoolExecutor(max_workers=4) as executor:
        sizes = list(executor.map(content_length, (urls[name] for name in names)))
    files = dict(zip(names, sizes, strict=True))
    selected = metadata_selection(files)
    assert selected, 'Terminal output contains no permitted evidence'
    paths = []
    for name, size in selected.items():
        path = (out / name).resolve()
        assert path.is_relative_to(out.resolve())
        fetch_metadata(urls[name], path, size)
        assert path.stat().st_size == size
        paths.append(path)
    quota = api.quota_view().gpu_quota
    stamp = now()
    receipt = {'time': stamp.isoformat(), 'job': job, 'account': item['account'],
        'kernel_slug': item['kernel_slug'], 'notebook_version': 1, 'remote_status': status,
        'weights_downloaded': False, 'remote_files_bytes': files,
        'remote_file_paths': sorted(urls), 'model_body_reads': False, 'signed_urls_stored': False,
        'quota_remaining_after': (quota.total_time_allowed-quota.time_used-quota.time_reserved).total_seconds()/3600,
        'files_sha256': {str(Path(p).relative_to(out)): sha(p) for p in paths}}
    atomic_json(out / 'terminal.json', receipt)
    with edit_claims(ROOT / 'outputs/handoff/kaggle-claims.json', timeout=30,
                     handoff=str(BUS / 'V27-NOW.md')) as doc:
        current = next(c for c in doc['claims'] if c['job'] == job)
        assert all(current[k] == item[k] for k in ('session', 'account', 'kernel_slug', 'notebook_version'))
        observe_remote_status(current, status, at=stamp)
        current.update(status='done' if status == 'COMPLETE' else 'failed',
            collected_at=stamp.isoformat(), quota_remaining_after=receipt['quota_remaining_after'])
    print(json.dumps({'job': job, 'status': status, 'metadata_files': len(paths), 'weights_downloaded': False}))


def raw_contract(job):
    work = HERE / 'exports' / job
    out = work / 'collected'
    plan, item = load(work / 'plan.local.json'), claim_for(job)
    review_path = ROOT / load(work / 'launch/preregistration.json')['checker']
    review = load(review_path)
    assert review['verdict'] == 'GO' and review['job'] == job
    for name, key in [('notebook.ipynb', 'notebook_sha256'), ('plan.local.json', 'plan_sha256'),
                      ('source/release.json', 'source_release_sha256'), ('preflight.json', 'preflight_sha256')]:
        assert sha(work / name) == review[key]
    terminal = load(out / 'terminal.json')
    assert terminal['job'] == job and terminal['weights_downloaded'] is False
    assert terminal['remote_status'] == 'COMPLETE' and terminal['kernel_slug'] == item['kernel_slug']
    assert terminal['notebook_version'] == item['notebook_version'] == 1
    for name, pin in terminal['files_sha256'].items():
        path = (out / name).resolve()
        assert path.is_relative_to(out.resolve()) and sha(path) == pin
    wall = load(out / 'wall-result.json')
    assert wall['exit_code'] == 0 and wall['hard_wall_seconds'] == 3600 and wall['physical_gpu_hour_cap'] == 2
    source, qualified = load(work / 'source/release.json'), load(out / 'release/release.json')
    result, runtime = load(out / 'merge-result.json'), load(out / 'runtime.json')
    size = merge_contract(source, qualified, result, runtime)
    assert result['release_sha256'] == sha(out / 'release/release.json')
    spec, provenance = plan['spec'], result['provenance']
    assert provenance['base_files_sha256'] == spec['base_sha256']
    assert provenance['adapter_files_sha256'] == spec['adapter_sha256']
    assert provenance['checkpoint_spec_sha256'] == source['checkpoint_spec_sha256']
    assert provenance['canonical_spec_sha256'] == hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    assert provenance['alpha'] == 1 and provenance['inference_transform'] == 'untied-merge-cache-i10'
    merge_path = out / 'release/package/models/llm/merge-receipt.json'
    assert sha(merge_path) == provenance['merge_receipt_sha256']
    assert sha(merge_path) == qualified['models']['llm']['files_sha256']['merge-receipt.json']
    merge = load(merge_path)
    assert merge['alpha'] == 1 and merge['embedding']['unchanged'] is True
    if 'soup' in spec:
        assert provenance['soup_second'] == spec['soup']['second']
        assert provenance['soup_coefficients'] == spec['soup']['coefficients']
        assert provenance['soup_parents'] == soup_runtime().parent_specs(spec)
        assert merge['embedding']['soup'] == {'method': 'uniform-merged-weights', 'coefficients': spec['soup']['coefficients']}
    else:
        assert 'soup_second' not in provenance and 'soup' not in merge['embedding']
    expected = {'release/package/models/' + model + '/' + name: count
                for model, record in qualified['models'].items() for name, count in record['files_bytes'].items()}
    actual = {name: count for name, count in terminal['remote_files_bytes'].items()
              if name.startswith('release/package/models/')}
    assert actual == expected
    return {'job': job, 'model_bytes': size, 'release_sha256': result['release_sha256'],
        'terminal_sha256': sha(out / 'terminal.json'), 'plan_sha256': sha(work / 'plan.local.json'),
        'base_files_sha256': spec['base_sha256'], 'adapter_files_sha256': spec['adapter_sha256'],
        'soup_second': spec.get('soup', {}).get('second'), 'models': qualified['models']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['metadata', 'produce', 'check'])
    parser.add_argument('job')
    args = parser.parse_args()
    assert args.job in {jobname(k,'merge') for k in REGISTRY}
    work = HERE / 'exports' / args.job
    with (work / 'collect.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.mode == 'metadata':
            metadata(args.job)
            return
        report = raw_contract(args.job)
        check = args.mode == 'check'
        path = BUS / 'C' / ('v27C-' + args.job + '-export-metadata.json') if check else work / 'metadata-produced.json'
        assert not path.exists(), 'Preserve the earlier result'
        report.update(time=now().isoformat(), verdict='GO' if check else 'PRODUCED_AWAIT_CHECKER',
            producer_metrics_read=False, separate_checker=check, weights_downloaded=False,
            scope='Remote inference export metadata and manifest bindings only; no local tensor rehash, image or parity approval.',
            checker_source_sha256=sha(Path(__file__)))
        atomic_json(path, report)
        print(json.dumps({k: report[k] for k in ('job', 'verdict', 'model_bytes', 'scope')}))


if __name__ == '__main__':
    main()
