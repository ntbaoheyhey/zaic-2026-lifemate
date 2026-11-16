"""Collect an immutable S1 job; model download/adoption is forbidden before18:00."""
import argparse
import datetime
import json
import re
import shutil
from pathlib import Path

from kaggle_common import BUS, atomic_json, authenticate, edit_claims, load, locked, now, sha
from v22_results import append_results
from kaggle_claims import quota_usage
from v24_release_collect import adopt, merge_contract, verify_model
from v24_release_lineage import verify_corrected_lineage

p = argparse.ArgumentParser()
p.add_argument('--job', required=True)
a = p.parse_args()
assert re.fullmatch(r'v24b-s1-(?:(merge|p50-p[01]|p30-p[01]|notebook-p[01])|c21-013-(paired|notebook)-p[01])-0[123]', a.job)
assert now() >= datetime.datetime.fromisoformat('2026-11-14T18:00:00+07:00')
job = Path('kaggle/jobs') / a.job
pre = load(job / 'cpu-preflight.json')
plan = pre['plan']; mode = plan['mode']
out = Path('outputs/kaggle') / a.job / 'collected'
saved = out / 'collection.json'
container = Path(pre.get('release_root', 'outputs/release/v24-solution1'))
if 'c21-013' in a.job:
    correction = load(container / 'source-correction.json')
    verify_corrected_lineage(a.job, container)
    assert plan['source_commit'] == correction['source_commit']
    assert plan['qualified_release_sha256'] == correction['qualified_release_sha256']
else:
    assert container == Path('outputs/release/v24-solution1')
context = container / 'context'
claim = next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == a.job)
assert claim['session'] == 'V24B'
if saved.exists():
    print(json.dumps({'job': a.job, 'status': load(saved)['status'], 'already_collected': True}))
    raise SystemExit

with locked(BUS / 'B-NOW.md'):
    path = BUS / 'B-NOW.md'; lines = path.read_text().splitlines()
    lines[3] = f'Current action: collect S1 {mode} {a.job};metadata first;verify all hashes before model adoption.'
    lines[-1] = 'Updated: ' + now().isoformat(); path.write_text('\n'.join(lines) + '\n')
api, _ = authenticate(claim['account'])
status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
if status not in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}:
    print(json.dumps({'job': a.job, 'status': status})); raise SystemExit
privacy = load(out.parent / 'launch/privacy.json')
assert privacy['private'] and privacy['group_editor_verified']
out.mkdir(parents=True, exist_ok=True)

def download(pattern):
    cursor = None
    while True:
        _, cursor = api.kernels_output(claim['kernel_slug'] + '/1', str(out),
            file_pattern=pattern, quiet=True, force=False, page_size=100, page_token=cursor)
        if not cursor:
            break

download(r'^(install|predict)[.]log$|^(runtime|wall-result|merge-result|qualification-result|input-receipt|qualified-release)[.]json$|^release/release[.]json$|^submission([.]traces[.]jsonl|[.]run[.]json|[.]jsonl)$|^result/jupyter_submission([.]traces[.]jsonl|[.]run[.]json|[.]jsonl)$|^executed-notebook[.]ipynb$')
if mode == 'paired':
    download(r'^(?:p50|p30)/(?:predict[.]log|(?:qualification-result|input-receipt|qualified-release)[.]json|submission(?:[.]traces[.]jsonl|[.]run[.]json|[.]jsonl))$')
quota = api.quota_view().gpu_quota
remaining = (quota.total_time_allowed - quota.time_used).total_seconds() / 3600
live_claim = next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == a.job)
usage = quota_usage(live_claim, remaining)
receipt = {'job': a.job, 'time': now().isoformat(), 'remote_status': status,
           'mode': mode, 'source_commit': plan['source_commit'],
           'kernel_slug': claim['kernel_slug'], 'notebook_version': 1,
           **usage,
           'quota_remaining_after': remaining, 'weights_downloaded': False,
           'status': 'TERMINAL_REVIEW_PENDING'}
atomic_json(out / 'terminal.json', receipt)
if status != 'COMPLETE' or load(out / 'wall-result.json')['exit_code'] != 0:
    with edit_claims(handoff=str(BUS / 'B-NOW.md')) as document:
        current = next(c for c in document['claims'] if c['job'] == a.job)
        current.update(status='done', collected_at=receipt['time'], last_remote_status=status,
                       gpu_hours_actual=receipt['gpu_hours_actual'], quota_remaining_after=remaining)
    raise RuntimeError('S1 phase failed; retained diagnostics; diagnose before a new attempt')

if mode == 'merge':
    qualified_path = out / 'release/release.json'
    qualified, result, runtime = load(qualified_path), load(out / 'merge-result.json'), load(out / 'runtime.json')
    source = load(container / 'source-release.json')
    size = merge_contract(source, qualified, result, runtime)
    assert result['release_sha256'] == sha(qualified_path)
    provenance = result['provenance']; spec = plan['spec']
    assert provenance['base_files_sha256'] == spec['base_sha256']
    assert provenance['adapter_files_sha256'] == spec['adapter_sha256']
    assert provenance['checkpoint_spec_sha256'] == source['checkpoint_spec_sha256']
    assert provenance['alpha'] == 1.0 and provenance['inference_transform'] == 'untied-merge-cache-i10'
    existing = load(context / 'release.json')
    if existing['status'] == 'source-only':
        free = shutil.disk_usage(context).free / 2**30
        assert free - size / 2**30 >= 80, 'Keep80GiB after downloading inference weights'
        names = ['release/package/models/' + model + '/' + name
                 for model, record in qualified['models'].items() for name in record['files_sha256']]
        download('^(?:' + '|'.join(re.escape(name) for name in names) + ')$')
        assert shutil.disk_usage(context).free / 2**30 >= 80
        actual = adopt(context, out / 'release/package/models', qualified_path,
                       out / 'merge-result.json', out / 'runtime.json')
    else:
        assert sha(context / 'release.json') == result['release_sha256'], 'Preserve different existing models'
        for name, record in qualified['models'].items():
            verify_model(context / 'package/models' / name, record)
        actual = {'status': 'MERGED_WEIGHTS_VERIFIED', 'release_sha256': result['release_sha256']}
    assert provenance['merge_receipt_sha256'] == sha(context / 'package/models/llm/merge-receipt.json')
    merge = load(context / 'package/models/llm/merge-receipt.json')
    assert merge['spec_sha256'] == provenance['canonical_spec_sha256'] and merge['alpha'] == 1.0
    assert merge['embedding']['unchanged'] is True
    receipt.update(status=actual['status'], weights_downloaded=True,
                   release_sha256=result['release_sha256'], model_bytes=size,
                   merge_result=str(out / 'merge-result.json'), merge_result_sha256=sha(out / 'merge-result.json'))
    atomic_json(container / 'merge-collection.json', receipt)
    with locked(BUS / 'B2C.json'):
        d = load(BUS / 'B2C.json'); d['s1_merge'] = {**receipt, 'context': str(context),
            'request': 'Use exact merged model hashes and executed FP16 alpha1 provenance in the F5 reproduction stage;GPU parity remains pending.'}
        d['updated'] = now().isoformat(); atomic_json(BUS / 'B2C.json', d)
else:
    phases = [('p50', 50, out / 'p50'), ('p30', 30, out / 'p30')] if mode == 'paired' else [(mode, plan['seconds'], out)]
    phase_receipts = {}
    for phase_mode, seconds, phase_root in phases:
        result = load(phase_root / 'qualification-result.json')
        assert result['status'] == 'COMPLETE_PARITY_REVIEW_PENDING'
        assert result['release_sha256'] == plan['qualified_release_sha256'] == sha(phase_root / 'qualified-release.json')
        assert result['source_commit'] == plan['source_commit'] and result['mode'] == phase_mode
        assert result['seconds'] == seconds and result['shard'] == plan['shard']
        assert result['gpu_parity_pass'] is False
        prediction = phase_root / ('result/jupyter_submission.jsonl' if phase_mode == 'notebook' else 'submission.jsonl')
        from v24_release_parity import read_rows, run_binding
        rows = read_rows(prediction, timed=True)
        run_binding(prediction.with_suffix('.run.json'), rows, plan['qualified_release_sha256'], seconds=seconds, shard=plan['shard'])
        phase_receipts[phase_mode] = {'prediction': str(prediction), 'prediction_sha256': sha(prediction),
                                     'shard': plan['shard'], 'seconds': seconds, 'phase_root': str(phase_root)}
    receipt.update(status='COMPLETE_COMPARISON_PENDING', shard=plan['shard'], phases=phase_receipts)
    if mode != 'paired':
        receipt.update(phase_receipts[mode])
receipt['files_sha256'] = {str(f.relative_to(out)): sha(f) for f in out.rglob('*')
                          if f.is_file() and f.name != 'collection.json'}
atomic_json(saved, receipt)
with edit_claims(handoff=str(BUS / 'B-NOW.md')) as document:
    current = next(c for c in document['claims'] if c['job'] == a.job)
    current.update(status='done', collected_at=receipt['time'], last_remote_status=status,
                   gpu_hours_actual=receipt['gpu_hours_actual'],
                   physical_gpu_hours_actual=receipt['physical_gpu_hours_actual'], quota_remaining_after=remaining)
append_results(BUS / 'RESULTS.jsonl', [{'session': 'B', 'time': receipt['time'],
    'model': 'F5-c1646 alpha1 + W-PL all5036e4', 'checkpoint': 'F5-c1646',
    'metric': 's1_' + mode + '_collection', 'value': receipt['status'], 'job': a.job,
    'source_commit': plan['source_commit'], 'parity_pass': False,
    'receipt': str(saved), 'receipt_sha256': sha(saved)}])
with (container / 'STATE.md').open('a') as stream:
    stream.write('\nCollected ' + a.job + ' at ' + now().isoformat() + ';' + receipt['status']
                 + ';receipt:' + str(saved) + '. GPU comparison remains a separate gate.\n')
print(json.dumps({k: receipt[k] for k in ('job', 'status', 'mode', 'weights_downloaded')}))
