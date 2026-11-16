"""Bounded v27.7 reconciliation using the existing collection/checker contracts."""
import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / p) for p in ('scripts', 'src', '.worktrees/ship/scripts',
    'outputs/handoff/v22/A/g1/operations-source-v1', 'outputs/kaggle/group-sharing-20261105-01')]
from lifemate.run_io import atomic_json
from kaggle_claims import edit_claims, observe_remote_status
from autopilot_state import locked

bus = root / 'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()

def write_new(path, value):
    assert not path.exists(), f'Preserve existing receipt: {path}'
    atomic_json(path, value)

def snapshot():
    claims = load(root / 'outputs/handoff/kaggle-claims.json')['claims']
    fields = ('job', 'account', 'session', 'status', 'notebook_version', 'last_remote_status',
              'last_verified_at', 'submitted_at', 'expected_end', 'local_weights_pending')
    active = [{k: c.get(k) for k in fields} for c in claims
        if c.get('session') in {'V27', 'V26A', 'V26B', 'V26D'}
        and c.get('status') in {'running', 'claimed', 'pushing', 'submitted', 'queued'}]
    print(json.dumps({'time': now(), 'disk_free_GiB': shutil.disk_usage(root).free / 2**30,
        'active_claims': active, 'done': sorted(p.name for p in bus.glob('v27-*.done'))}), flush=True)

def remote_metadata(job):
    from v25_collect import authenticate
    from share_records import metadata
    assert re.fullmatch(r'v26a-[a-z0-9-]+', job)
    claim = next(c for c in load(root / 'outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == job)
    assert claim['session'] in {'V27', 'V26A'} and claim['notebook_version'] == 1
    launch = root / 'outputs/kaggle' / job / 'launch'
    local = load(launch / 'kernel/kernel-metadata.json')
    api = authenticate(root, claim['account'])
    with api.build_kaggle_client() as client:
        detail = metadata(client, {'kind': 'kernels', 'ref': claim['kernel_slug']})
    assert detail['currentVersionNumber'] == 1 and detail['ref'] == claim['kernel_slug']
    assert detail['isPrivate'] and detail['enableGpu'] and detail['machineShape'] == 'NvidiaTeslaT4'
    assert set(detail['kernelDataSources']) == set(local['kernel_sources'])
    assert set(detail['datasetDataSources']) == set(local['dataset_sources'])
    write_new(launch / 'remote-metadata-v1.json', {'time': now(), 'job': job,
        'kernel_slug': claim['kernel_slug'], 'notebook_version': 1, 'metadata': detail})
    print(json.dumps({'job': job, 'version': 1, 'hardware': detail['machineShape'], 'attachments': 'MATCH'}), flush=True)

def g1e_read():
    from v25_collect import authenticate
    from share_records import metadata
    from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
    job = 'v26a-g1e-final-02'
    launch = root / 'outputs/kaggle' / job / 'launch'
    meta, push = load(launch / 'kernel/kernel-metadata.json'), load(launch / 'push-result.json')
    api = authenticate(root, 'acc1')
    with api.build_kaggle_client() as client:
        request = IntrospectTokenRequest()
        request.token = client.api_token
        identity = client.security.oauth_client.introspect_token(request)
        assert identity.active and identity.username == meta['id'].split('/')[0]
        detail = metadata(client, {'kind': 'kernels', 'ref': meta['id']})
    status = str(api.kernels_status(meta['id']).status).split('.')[-1]
    parent = next(c for c in load(root / 'outputs/handoff/kaggle-claims.json')['claims']
                  if c['job'] == 'v26a-g1e-final-01')
    parent_status = str(api.kernels_status(parent['kernel_slug']).status).split('.')[-1]
    assert push['versionNumber'] == detail['currentVersionNumber'] == 1
    assert push['ref'].removeprefix('/code/') == meta['id'] and detail['isPrivate']
    record = {'time': now(), 'job': job, 'remote_status': status, 'parent_status': parent_status,
        'exact_owner_verified': True, 'current_version': 1, 'private': True,
        'invalid_kernel_sources': push.get('invalidKernelSources', []),
        'expected_kernel_sources': meta['kernel_sources'],
        'actual_kernel_sources': detail['kernelDataSources'],
        'push_result_sha256': sha(launch / 'push-result.json'), 'retry_performed': False,
        'binding_GO': not push.get('invalidKernelSources')
            and set(detail['kernelDataSources']) == set(meta['kernel_sources'])}
    write_new(launch / 'reconciliation-v277.json', record)
    with edit_claims(root / 'outputs/handoff/kaggle-claims.json', timeout=30,
                     handoff=str(bus / 'V27-NOW.md')) as doc:
        claim = next(c for c in doc['claims'] if c['job'] == job)
        assert claim['account'] == 'acc1' and claim['session'] == 'V27'
        claim['notebook_version'] = 1
        claim['push_binding_GO'] = record['binding_GO']
        claim['push_reconciliation'] = str((launch / 'reconciliation-v277.json').relative_to(root))
        observe_remote_status(claim, status, at=datetime.fromisoformat(record['time']))
    print(json.dumps({k: record[k] for k in ('job', 'remote_status', 'parent_status', 'binding_GO', 'retry_performed')}), flush=True)

def proof_contract(out):
    from v24_release_parity import read_rows, run_binding
    job = 'v27b-proof1-pre-p50-p0-01'
    work = root / 'outputs/release/v26-s2-pre/proof1-pre-v27'
    plan = load(work / (job + '.plan.json'))
    review = load(bus / 'C/v27C-Proof1-pre-plan.json')
    assert review['verdict'] == 'GO' and sha(work / (job + '.plan.json')) == review['plan_sha256']
    assert sha(work / (job + '.ipynb')) == review['notebook_sha256']
    assert sha(out.parent / 'launch/kernel/notebook.ipynb') == review['notebook_sha256']
    assert plan['mode'] == 'p50' and plan['shard'] == 0 and plan['seconds'] == 50
    q = load(out / 'qualification-result.json')
    assert q['status'] == 'COMPLETE_PARITY_REVIEW_PENDING'
    assert q['release_sha256'] == plan['qualified_release_sha256'] == sha(out / 'qualified-release.json')
    assert q['source_commit'] == plan['source_commit'] and q['mode'] == 'p50'
    assert q['seconds'] == 50 and q['shard'] == 0 and not q['gpu_parity_pass']
    assert load(out / 'wall-result.json')['exit_code'] == 0
    release = load(out / 'qualified-release.json')
    original = load(work / 'proof1/release.json')
    assert release == original and release['source_commit'] == plan['source_commit']
    rows = read_rows(out / 'submission.jsonl', timed=True)
    binding = run_binding(out / 'submission.run.json', rows, sha(out / 'qualified-release.json'), seconds=50, shard=0)
    return plan, release, rows, binding

def collect_proof():
    from v25_collect import authenticate
    job = 'v27b-proof1-pre-p50-p0-01'
    out = root / 'outputs/kaggle' / job / 'collected'
    assert not (out / 'collection.json').exists()
    claim = next(c for c in load(root / 'outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == job)
    assert (claim['session'], claim['account'], claim['notebook_version']) == ('V27', 'acc19', 1)
    privacy = load(out.parent / 'launch/privacy.json')
    assert privacy['private'] and privacy['group_editor_verified']
    api = authenticate(root, 'acc19')
    status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    assert status in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}
    out.mkdir(parents=True, exist_ok=True)
    pattern = r'^(install|predict)[.]log$|^(runtime|wall-result|qualification-result|input-receipt|qualified-release)[.]json$|^submission([.]traces[.]jsonl|[.]run[.]json|[.]jsonl)$'
    cursor, seen = None, set()
    while True:
        _, cursor = api.kernels_output(claim['kernel_slug'] + '/1', str(out),
            file_pattern=pattern, quiet=True, force=False, page_size=100, page_token=cursor)
        if not cursor:
            break
        assert cursor not in seen
        seen.add(cursor)
    receipt = {'time': now(), 'job': job, 'remote_status': status,
        'kernel_slug': claim['kernel_slug'], 'notebook_version': 1, 'weights_downloaded': False,
        'files_sha256': {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}}
    write_new(out / 'terminal.json', receipt)
    assert status == 'COMPLETE'
    plan, release, rows, binding = proof_contract(out)
    receipt.update(status='COMPLETE_COMPARISON_PENDING', mode='p50', shard=0,
        source_commit=plan['source_commit'], runtime_binding=binding,
        release_sha256=sha(out / 'qualified-release.json'))
    write_new(out / 'collection.json', receipt)
    with edit_claims(root / 'outputs/handoff/kaggle-claims.json', timeout=30,
                     handoff=str(bus / 'V27-NOW.md')) as doc:
        current = next(c for c in doc['claims'] if c['job'] == job)
        observe_remote_status(current, status, at=datetime.fromisoformat(receipt['time']))
        current.update(status='done', collected_at=receipt['time'])
    print(json.dumps({'job': job, 'status': receipt['status'], 'samples': len(rows)}), flush=True)

def check_proof():
    from v24_release_parity import read_rows, p50_comparison, timing
    job = 'v27b-proof1-pre-p50-p0-01'
    out = root / 'outputs/kaggle' / job / 'collected'
    col = load(out / 'collection.json')
    assert col['remote_status'] == 'COMPLETE' and col['notebook_version'] == 1
    for name, pin in col['files_sha256'].items():
        path = (out / name).resolve()
        assert path.is_relative_to(out.resolve()) and sha(path) == pin
    plan, release, rows, binding = proof_contract(out)
    reference = root / load(bus / 'A2B.json')['solution1_llm']['public_file']
    assert sha(reference) == release['reference_public_sha256']
    all_rows = read_rows(reference, timed=False)
    assert len(all_rows) == 634
    comparison = p50_comparison(all_rows[:317], rows, expected=317)
    report = {'time': now(), 'job': job, 'verdict': 'GO' if comparison['all_identical'] else 'NO-GO',
        'scope': 'All-off S1 Proof1 shard0 only; no full634, freeze, final image or shipping approval.',
        **comparison, 'source_commit': plan['source_commit'], 'controller_commit': plan['controller_commit'],
        'reference_sha256': sha(reference), 'prediction_sha256': sha(out / 'submission.jsonl'),
        'collection_sha256': sha(out / 'collection.json'), 'latency': timing(rows),
        'runtime_binding': binding, 'producer_metrics_read': False, 'separate_checker': True}
    target = bus / 'C/v27C-Proof1-pre-result.json'
    write_new(target, report)
    print(json.dumps({k: report[k] for k in ('job', 'verdict', 'identical', 'samples')}), flush=True)

def register_a152():
    records = []
    for path in sorted((bus / 'C').glob('v27C-v26a-*-a152-*.json')):
        a = load(path)
        if not a.get('raw_child_and_parent_reexecuted'):
            continue
        assert a['verdict'] in {'GO', 'NO-GO'} and a['samples'] == 152 and not a['producer_metrics_read']
        d = root / 'outputs/kaggle' / a['job']
        assert sha(d / 'collected/collection.json') == a['collection_sha256']
        assert sha(d / 'launch/plan.local.json') == a['plan_sha256']
        assert a['delta_unrounded'] == a['value'] - a['parent_value']
        records.append({'time': now(), 'session': 'V27', 'metric': 'matched-A152-final-independent',
            **{k: a[k] for k in ('job', 'value', 'parent_value', 'delta_unrounded', 'parent_job', 'samples',
                                  'collection_sha256', 'plan_sha256', 'g1_matched_public', 'verdict')},
            'checker': str(path.relative_to(root)), 'checker_sha256': sha(path), 'final_selection': False})
    added = []
    with locked(bus / 'RESULTS.jsonl'):
        old = [json.loads(line) for line in (bus / 'RESULTS.jsonl').read_text().splitlines() if line.strip()]
        with (bus / 'RESULTS.jsonl').open('a') as stream:
            for row in records:
                if not any(r.get('job') == row['job'] and r.get('metric') == row['metric'] for r in old):
                    stream.write(json.dumps(row) + '\n')
                    added.append(row['job'])
    with locked(bus / 'A2B.json'):
        data = load(bus / 'A2B.json')
        selected = data.get('final_llm')
        data.setdefault('v27_final_wave', {})['checked_matched_a152'] = {r['job']: r for r in records}
        data['updated_at'] = now()
        assert data.get('final_llm') == selected
        atomic_json(bus / 'A2B.json', data)
    print(json.dumps({'registered': added, 'checked_measurements': len(records), 'selection_changed': False}), flush=True)

def register_public():
    records = []
    for path in sorted((bus / 'C').glob('v27C-*-delivery-v277.json')):
        r = load(path)
        assert r['verdict'] == 'GO' and r['separate_checker'] and not r['producer_metrics_read']
        assert r['delivery_verdict'] in {'GO', 'NO-GO'} and sha(root / r['file']) == r['sha256']
        assert r['kit_validation']['samples'] == 634 and r['kit_validation']['kit_validation_exit'] == 0
        c = r['counters']
        row = {'time': now(), 'session': 'V27', 'job': r['job'],
            'metric': 'public-final-measurement-independent', 'file': r['file'], 'sha256': r['sha256'],
            'verdict': r['verdict'], 'delivery_verdict': r['delivery_verdict'],
            'delivery_reasons': r['delivery_reasons'], 'source_commit': r['source_commit'],
            'counters': c, 'A152': r['A152'], 'max_scored_identity_pct': r['max_scored_identity_pct'],
            'checker': str(path.relative_to(root)), 'checker_sha256': sha(path),
            'public_score': None, 'public_submission': False, 'public_budget_used': 0}
        records.append(row)
        line = (f"| [V27] {r['job']} | {r['file']} | {r['sha256']} | {c['empty_then_ask']} | "
            f"{c['read_only_stops']} | {c['spurious_write_proxy']} | {c['samples_over_27_5s_on_t4']} | "
            f"{c['timeouts_at_50s']} | {r['A152']['delta']} | {r['delivery_verdict']} (§P) | unscored | {path.relative_to(root)} |")
        with locked(bus / 'PUBLIC.md'):
            text = (bus / 'PUBLIC.md').read_text()
            if f"| [V27] {r['job']} |" not in text:
                header = '\n\n## [V27] Final public wave — independently checked under §P\n\n| Job | File | SHA256 | Empty→ask | Read-only | Write proxy | T4>27.5s | Timeout50 | A152 delta | Delivery | Public score | Receipt |\n|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---|\n'
                if '## [V27] Final public wave — independently checked under §P' not in text:
                    text += header
                (bus / 'PUBLIC.md').write_text(text.rstrip() + '\n' + line + '\n')
    with locked(bus / 'RESULTS.jsonl'):
        old = [json.loads(line) for line in (bus / 'RESULTS.jsonl').read_text().splitlines() if line.strip()]
        with (bus / 'RESULTS.jsonl').open('a') as stream:
            for row in records:
                if not any(r.get('job') == row['job'] and r.get('metric') == row['metric'] for r in old):
                    stream.write(json.dumps(row) + '\n')
    with locked(bus / 'A2B.json'):
        data = load(bus / 'A2B.json')
        data.setdefault('v27_final_wave', {}).setdefault('checked_public', {}).update({r['job']: r for r in records})
        data['updated_at'] = now()
        atomic_json(bus / 'A2B.json', data)
    print(json.dumps({'registered': [{'job': r['job'], 'delivery': r['delivery_verdict'],
        'max_identity_pct': r['max_scored_identity_pct'], 'empty_then_ask': r['counters']['empty_then_ask'],
        'read_only_stops': r['counters']['read_only_stops']} for r in records], 'public_budget_used': 0}), flush=True)

if __name__ == '__main__':
    modes = {'snapshot': snapshot, 'g1e-read': g1e_read, 'collect-proof': collect_proof,
             'check-proof': check_proof, 'register-a152': register_a152, 'register-public': register_public}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=[*modes, 'metadata'])
    parser.add_argument('--job')
    args = parser.parse_args()
    if args.mode == 'metadata':
        remote_metadata(args.job)
    else:
        modes[args.mode]()
