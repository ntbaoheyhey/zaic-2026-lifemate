"""Check new W4b qualification source from raw pinned bytes, not producer metrics."""
import base64
import hashlib
import json
import sys
import zlib
from pathlib import Path
from common import ROOT, HERE, job, load, sha, write, now
from parity_contract import source_check_path
from v26_release_weights import MATCHED
from v26_release_config import runtime_selection


def check(key):
    assert key in ('s81', 's82', 's83')
    work = HERE / 'qualification' / key
    source = work / 'source'
    release, receipt = load(source / 'release.json'), load(work / 'source-receipt.json')
    export = HERE / 'exports' / job(key, 'merge') / 'collected'
    exported = load(export / 'release/release.json')
    bus = ROOT / 'outputs/handoff/v22'
    expcheck = bus / 'C' / ('v27C-' + job(key, 'merge') + '-export-metadata.json')
    pubcheck = bus / 'C' / ('v27C-' + job(key) + '-delivery-v281.json')
    er, pr = load(expcheck), load(pubcheck)
    assert er['verdict'] == pr['verdict'] == 'GO' and er['separate_checker'] and pr['separate_checker']
    assert er['release_sha256'] == sha(export / 'release/release.json')
    assert er['terminal_sha256'] == sha(export / 'terminal.json')
    assert pr['kit_validation']['samples'] == 634 and pr['kit_validation']['kit_validation_exit'] == 0
    assert sha(ROOT / pr['file']) == pr['sha256'] == release['reference_public_sha256']
    assert sha(pubcheck) == receipt['public_delivery_checker_sha256']
    assert sha(expcheck) == receipt['export_checker_sha256']
    plan = load(ROOT / 'outputs/kaggle' / job(key) / 'launch/plan.local.json')
    assert release['checkpoint_spec_sha256'] == plan['pins']['spec.json']
    assert pr['spec'] == json.loads(base64.b64decode(plan['files']['spec.json'], validate=True))
    assert release['status'] == exported['status'] == 'qualification'
    assert release['weights_export_sha256'] == receipt['export_release_sha256'] == er['release_sha256']
    assert release['models'] == exported['models']
    assert all(release[k] == exported[k] for k in MATCHED)
    assert release['source_commit'] == 'f616445c4b17ac671406813d2f2d62c985e3b3f4'
    frozen = load(bus / 'C/v27C-VK2-source.json')
    assert frozen['verdict'] == 'GO'
    baseline_release = load(ROOT / 'outputs/release/v27-g1d-c720/source-preparation-v279/source/release.json')
    assert release['source_sha256'] == baseline_release['source_sha256']
    assert release['controller_commit'] == '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
    assert load(bus / 'D2B.json')['controller_freeze']['commit'] == release['controller_commit']
    for name, pin in frozen['source_sha256'].items():
        if not name.startswith('tests/'):
            assert release['source_sha256']['package/' + name] == pin
    payload = load(work / 'payload.json')
    packed = ROOT / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
    assert sha(packed) == payload['baseline_plan_sha256']
    baseline = json.loads(zlib.decompress(packed.read_bytes()))
    assert payload['release'].encode() == (source / 'release.json').read_bytes()
    for name, pin in release['source_sha256'].items():
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        raw = payload['overrides'][name].encode() if name in payload['overrides'] else base64.b64decode(baseline['files'][name.removeprefix('package/')], validate=True)
        assert hashlib.sha256(raw).hexdigest() == pin == sha(source / name)
        assert (work / 'roundtrip' / name).read_bytes() == raw
    selected = runtime_selection(source, release, require_models=False)['controller']
    assert selected['recover_empty_search'] and selected['date_table'] and selected['max_recovery_calls'] == 3
    assert selected['untranslated_fallback'] is False
    jobs = [r for r in load(HERE / 'parity-registry.json')['jobs'] if r['candidate'] == key]
    assert len(jobs) == 5 and {r['job'] for r in jobs} == {r['job'] for r in receipt['jobs']}
    reports = []
    for row in jobs:
        name = row['job']; p = load(work / (name + '.template.json'))
        assert (p['job'], p['mode'], p['shard'], p['seconds']) == (name, row['mode'], row['shard'], row['seconds'])
        assert p['qualified_release_sha256'] == sha(source / 'release.json')
        assert p['reused_model_release_sha256'] == er['release_sha256']
        assert p['source_commit'] == release['source_commit'] and p['policy'] == 'v26-B'
        assert not p['training'] and not p['preparation_only'] and p['D_controller_freeze_required']
        assert 'hard_wall_seconds' not in p and 'physical_gpu_hour_cap' not in p
        expected = next(r for r in receipt['jobs'] if r['job'] == name)
        assert expected['template_sha256'] == sha(work / (name + '.template.json'))
        reports.append({'job': name, 'template_sha256': expected['template_sha256']})
    assert receipt['datasets'] == load(ROOT / 'outputs/release/v26-s2-pre/proof1-pre-v27/receipt.json')['datasets']
    assert receipt['kernels'] == [load(export / 'terminal.json')['kernel_slug']]
    assert receipt['source_release_sha256'] == sha(source / 'release.json')
    assert receipt['payload_sha256'] == sha(work / 'payload.json')
    report = {'time': now().isoformat(), 'verdict': 'GO', 'separate_checker': True,
        'candidate': key, 'source_release_sha256': sha(source / 'release.json'),
        'source_receipt_sha256': sha(work / 'source-receipt.json'), 'payload_sha256': sha(work / 'payload.json'),
        'public_checker_sha256': sha(pubcheck), 'export_checker_sha256': sha(expcheck),
        'reference_public_sha256': pr['sha256'], 'export_release_sha256': er['release_sha256'],
        'jobs': reports, 'source_files_independently_decoded': len(release['source_sha256']),
        'producer_metrics_read': False, 'GPU_parity_approved': False, 'image_approved': False,
        'scope': 'New candidate source, exact public reference and remote export only; no score or parity approval'}
    write(source_check_path(key), report)
    print(json.dumps({'candidate': key, 'verdict': 'GO', 'source_files': report['source_files_independently_decoded']}))


if __name__ == '__main__':
    check(sys.argv[1])
