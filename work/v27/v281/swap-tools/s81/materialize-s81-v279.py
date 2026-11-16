"""Attach checked s81 provenance and clone exact local tensors into a new context."""
import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[5]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s81', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]
import argparse
import copy
import json
import os
import shutil
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
from s81_export_contract_v279 import BASE, BUS, LOCAL, ROOT, load, sha
from storage_clone_v279 import identity, native_clone
from v20_g1_evaluate import verify_files
from v22_release_reproduction import attach, validate, verify
from v24_release_collect import verify_model

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    required = [BUS / 'C/v27C-s81-local-weights-v279.json', BUS / 'C/v27C-s81-dossier-v281.json', BUS / 'C/v27C-s81-parity-source-v281.json']
    missing = [str(p.relative_to(ROOT)) for p in required if not p.exists()]
    if missing:
        print(json.dumps({'status': 'BLOCKED_CHECKED_INPUTS', 'missing': missing, 'mutated': False}))
        return 2 if args.execute else 0
    reviews = [load(p) for p in required]
    assert all(r['verdict'] == 'GO' and r['separate_checker'] for r in reviews)
    weights, dossier_review, plans = reviews
    assert dossier_review['complete_attachable'] and dossier_review['remaining_unreviewed_findings'] == 0
    source = ROOT / 'work/v27/v281/qualification/s81/source'
    dossier = ROOT / 'work/v27/v281/dossiers/s81/checked'
    assert sha(dossier / 'manifest.json') == dossier_review['manifest_sha256']
    for name, pin in load(dossier / 'manifest.json')['files_sha256'].items():
        assert sha(dossier / name) == pin
    descriptor = load(dossier / 'reproduction.json')
    assert sha(dossier / 'reproduction.json') == dossier_review['descriptor_sha256']
    qualified = load(source / 'release.json')
    assert sha(source / 'release.json') == plans['source_release_sha256']
    assert qualified['status'] == 'qualification' and qualified['source_commit'] == 'f616445c4b17ac671406813d2f2d62c985e3b3f4'
    assert qualified['models'] == weights['models'] == load(LOCAL / 'release/release.json')['models']
    assert sha(LOCAL / 'release/release.json') == weights['release_sha256'] == dossier_review['export_release_sha256']
    assert sha(LOCAL / 'collection.json') == weights['collection_sha256']
    verify_files(source, qualified['source_sha256'])
    validate(descriptor, qualified)
    assert len(descriptor['stages']) == 14 and descriptor['complete_attachable']
    assert not (BASE / 'context-v279').exists() and not (BASE / 'materialization-v279.json').exists()
    assert shutil.disk_usage(ROOT).free >= 95 * 2**30
    assert datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat() < '2026-11-16T22:00:00+07:00'
    clone_review = load(BUS / 'C/v27C-storage-clone-probe-v279.json')
    assert clone_review['verdict'] == 'GO' and clone_review['implementation_sha256'] == sha(ROOT / 'work/v27/storage_clone_v279.py')
    if not args.execute:
        print(json.dumps({'status': 'READY_CHECKED_CONTEXT', 'mutated': False}))
        return 0
    for component, model in qualified['models'].items():
        verify_model(LOCAL / 'release/package/models' / component, model)
    lock = ROOT / 'outputs/handoff/mac-model.lockdir'
    lock.mkdir()
    try:
        (lock / 'owner.json').write_text(json.dumps({'pid': os.getpid(), 'operation': 's81-materialize', 'time': datetime.now().astimezone().isoformat()}) + '\n')
        context = BASE / 'context-v279'
        context.mkdir()
        release = copy.deepcopy(qualified)
        release['source_sha256'] = {n: p for n, p in qualified['source_sha256'].items() if not n.startswith('training_code/')}
        for name, pin in release['source_sha256'].items():
            target = context / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / name, target)
            assert sha(target) == pin
        (context / 'release.json').write_text(json.dumps(release, indent=2) + '\n')
        shutil.copytree(dossier / 'receipts', context / 'training_code/receipts')
        attach(context, dossier, descriptor)
        release = load(context / 'release.json')
        clones = []
        for component, model in release['models'].items():
            for name, pin in model['files_sha256'].items():
                original = LOCAL / 'release/package/models' / component / name
                before = identity(original)
                target = context / 'package/models' / component / name
                target.parent.mkdir(parents=True, exist_ok=True)
                native_clone(original, target)
                assert sha(target) == pin and identity(original) == before
                assert target.stat().st_nlink == 1
                assert shutil.disk_usage(ROOT).free >= 80 * 2**30
                clones.append({'component': component, 'name': name, 'sha256': pin, 'original': before, 'clone': identity(target)})
        verify_files(context, release['source_sha256'])
        assert verify(context, release) == descriptor
        record = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
            'status': 'MATERIALIZED_QUALIFICATION_ONLY', 'source_commit': release['source_commit'],
            'release_sha256': sha(context / 'release.json'), 'qualified_release_sha256': sha(source / 'release.json'),
            'dossier_checker_sha256': sha(required[1]), 'local_weights_checker_sha256': sha(required[0]),
            'source_files': len(release['source_sha256']), 'models_native_cloned': True, 'clones': clones,
            'model_loaded': False, 'sealed': False, 'image_approved': False,
            'free_gib': shutil.disk_usage(ROOT).free / 2**30}
        with (BASE / 'materialization-v279.json').open('x') as handle:
            json.dump(record, handle, indent=2)
        print(json.dumps({k: v for k, v in record.items() if k != 'clones'}))
    finally:
        (lock / 'owner.json').unlink()
        lock.rmdir()
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
