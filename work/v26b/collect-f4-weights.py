"""Collect only the registered F4 inference export; never touch S1 or launch jobs."""
import fcntl
import hashlib
import json
import re
import shutil
from pathlib import Path

from kaggle_common import BUS, atomic_json, authenticate, load, locked, now, sha
from kaggle_claims import edit_claims, observe_remote_status, quota_usage
from v22_results import append_results
from v24_release_collect import adopt, merge_contract, verify_model

JOB = 'v26b-f4-merge-01'
ROOT = Path('outputs/release/v26-s2-pre')
OUT = Path('outputs/kaggle') / JOB / 'collected'
CONTEXT = ROOT / 'weights-export-context'
PREP = Path('work/v26b/f4-weights-preparation')


def main():
    claim = next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == JOB)
    assert claim['session'] == 'V26B' and claim['account'] == 'acc19'
    assert claim['attempt'] == claim['notebook_version'] == 1
    assert load(OUT.parent / 'launch/push-result.json')['versionNumber'] == 1
    saved = OUT / 'collection.json'
    if saved.exists():
        print(json.dumps({'job': JOB, 'status': load(saved)['status'], 'already_collected': True}))
        return
    api, _ = authenticate(claim['account'])
    status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    observed = {'time': now().isoformat(), 'job': JOB, 'status': status}
    atomic_json(ROOT / 'f4-export-status.json', observed)
    with edit_claims(handoff=str(BUS / 'B-NOW.md'), timeout=60) as claims:
        current = next(c for c in claims['claims'] if c['job'] == JOB)
        observe_remote_status(current, status, at=now())
    if status not in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}:
        print(json.dumps(observed))
        return
    privacy = load(OUT.parent / 'launch/privacy.json')
    assert privacy['private'] and privacy['group_editor_verified']
    pre = load(PREP / 'preflight.json')
    plan = load(PREP / 'plan.local.json')
    assert sha(PREP / 'plan.local.json') == pre['plan_sha256']
    assert sha(PREP / 'source/release.json') == pre['source_release_sha256']
    OUT.mkdir(parents=True, exist_ok=True)
    with locked(BUS / 'B-NOW.md'):
        path = BUS / 'B-NOW.md'; lines = path.read_text().splitlines()
        lines[2] = 'Current action: collect F4 terminal metadata, verify pins, then inference weights; S1 protected.'
        lines[-1] = 'Updated: ' + now().isoformat()
        path.write_text('\n'.join(lines) + '\n')

    def download(pattern):
        token = None
        seen = set()
        while True:
            _, token = api.kernels_output(claim['kernel_slug'] + '/1', str(OUT),
                file_pattern=pattern, quiet=True, force=False, page_size=100, page_token=token)
            if not token:
                break
            assert token not in seen, 'Repeated output page cursor'
            seen.add(token)

    download(r'^install[.]log$|^(runtime|wall-result|merge-result)[.]json$|^release/release[.]json$')
    quota = api.quota_view().gpu_quota
    remaining = (quota.total_time_allowed - quota.time_used).total_seconds() / 3600
    claim = next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == JOB)
    receipt = {'time': now().isoformat(), 'job': JOB, 'mode': 'merge',
               'remote_status': status, 'notebook_version': 1,
               'source_commit': plan['source_commit'],
               **quota_usage(claim, remaining), 'quota_remaining_after': remaining,
               'weights_downloaded': False, 'parity_measured': False,
               'final_controller_integrated': False, 'S1_unchanged': True,
               'status': 'TERMINAL_REVIEW_PENDING'}
    atomic_json(OUT / 'terminal.json', receipt)
    wall = load(OUT / 'wall-result.json') if (OUT / 'wall-result.json').exists() else {}
    if status != 'COMPLETE' or wall.get('exit_code') != 0:
        receipt['status'] = 'FAILED_DIAGNOSIS_REQUIRED'
    else:
        assert wall['hard_wall_seconds'] == 3600 and wall['physical_gpu_hour_cap'] == 2
        qualified_path = OUT / 'release/release.json'
        qualified = load(qualified_path)
        result, runtime = load(OUT / 'merge-result.json'), load(OUT / 'runtime.json')
        source = load(PREP / 'source/release.json')
        size = merge_contract(source, qualified, result, runtime)
        assert result['release_sha256'] == sha(qualified_path)
        spec, provenance = plan['spec'], result['provenance']
        assert provenance['base_files_sha256'] == spec['base_sha256']
        assert provenance['adapter_files_sha256'] == spec['adapter_sha256']
        assert provenance['checkpoint_spec_sha256'] == pre['spec_sha256']
        assert provenance['canonical_spec_sha256'] == hashlib.sha256(
            json.dumps(spec, sort_keys=True).encode()).hexdigest()
        assert provenance['alpha'] == 1 and provenance['inference_transform'] == 'untied-merge-cache-i10'
        if not CONTEXT.exists():
            shutil.copytree(PREP / 'source', CONTEXT)
        if load(CONTEXT / 'release.json')['status'] == 'source-only':
            free = shutil.disk_usage(ROOT).free
            assert free >= 95 * 1024**3 and free - size >= 80 * 1024**3
            names = ['release/package/models/' + name + '/' + relative
                     for name, model in qualified['models'].items()
                     for relative in model['files_sha256']]
            download('^(?:' + '|'.join(re.escape(name) for name in names) + ')$')
            assert shutil.disk_usage(ROOT).free >= 80 * 1024**3
            adopt(CONTEXT, OUT / 'release/package/models', qualified_path,
                  OUT / 'merge-result.json', OUT / 'runtime.json')
        else:
            assert sha(CONTEXT / 'release.json') == result['release_sha256']
            for name, model in qualified['models'].items():
                verify_model(CONTEXT / 'package/models' / name, model)
        merged = CONTEXT / 'package/models/llm/merge-receipt.json'
        assert sha(merged) == provenance['merge_receipt_sha256']
        merge = load(merged)
        assert merge['spec_sha256'] == provenance['canonical_spec_sha256']
        assert merge['alpha'] == 1 and merge['embedding']['unchanged'] is True
        receipt.update(status='MERGED_WEIGHTS_VERIFIED', weights_downloaded=True,
                       context=str(CONTEXT), model_bytes=size,
                       release_sha256=result['release_sha256'])
    receipt['files_sha256'] = {str(p.relative_to(OUT)): sha(p) for p in OUT.rglob('*')
                              if p.is_file() and p.name != 'collection.json'}
    atomic_json(saved, receipt)
    atomic_json(ROOT / 'f4-merge-collection.json', receipt)
    with edit_claims(handoff=str(BUS / 'B-NOW.md'), timeout=60) as claims:
        current = next(c for c in claims['claims'] if c['job'] == JOB)
        current.update(status='done', collected_at=receipt['time'], last_remote_status=status,
                       **{k: receipt[k] for k in ['gpu_hours_actual',
                           'physical_gpu_hours_actual', 'quota_remaining_after']})
    for filename in ['B2A.json', 'B2C.json']:
        path = BUS / filename
        with locked(path):
            bus = load(path); bus['f4_weights_export'] = receipt
            bus['updated_at'] = now().isoformat(); atomic_json(path, bus)
    append_results(BUS / 'RESULTS.jsonl', [{
        'session': 'B', 'time': receipt['time'], 'model': 'F4-c6188 alpha1 + WPL all5036e4',
        'checkpoint': 'F4-c6188', 'metric': 'v26_f4_inference_export',
        'value': receipt['status'], 'job': JOB, 'parity_pass': False,
        'receipt': str(saved), 'receipt_sha256': sha(saved),
    }])
    with (ROOT / 'STATE.md').open('a') as handle:
        handle.write('\n' + receipt['time'] + ': F4 export collected: ' + receipt['status'] +
                     '. Receipt ' + str(saved) + '; no controller/parity/image qualification.\n')
    print(json.dumps({k: receipt[k] for k in ['job', 'status', 'weights_downloaded']}))
    if receipt['status'] != 'MERGED_WEIGHTS_VERIFIED':
        raise SystemExit(1)


if __name__ == '__main__':
    with (ROOT / 'f4-collector.lock').open('a') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        main()
