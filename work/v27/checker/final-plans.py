"""Independently decode final public/A152 transports before GPU admission."""
import argparse
import base64
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(repo / 'scripts'), str(repo / 'src')]
from v22_assets import expand_assets
from v26a_kaggle import current_review, sealed
from v26a_measure import OVERLAYS
from v26a_training_plan import sha
from v27a_final_a152 import checked_public
from lifemate.run_io import atomic_json


def review(arm):
    bp_path = repo / f'work/v27/final-wave/{arm}.json'
    bp = json.loads(bp_path.read_text())
    c_path = repo / f'outputs/handoff/v22/C/v27C-g1{arm}-final-checkpoint.json'
    checkpoint = json.loads(c_path.read_text())
    assert checkpoint['verdict'] == 'GO' and checkpoint['blueprint_sha256'] == sha(bp_path)
    paths = [repo / 'outputs/kaggle' / bp[k] / 'launch' for k in ('public_job', 'a152_job')]
    public, public_pre, _ = sealed(paths[0])
    a152, a152_pre, _ = sealed(paths[1])
    current_review(repo, public)
    current_review(repo, a152)
    original = json.loads((repo / bp['original_path']).read_text())
    expanded = expand_assets(a152, paths[1].parent / 'shared-assets')
    source_pins = {}
    for name, encoded in public['files'].items():
        raw = base64.b64decode(encoded, validate=True)
        pin = hashlib.sha256(raw).hexdigest()
        assert pin == public['pins'][name] == expanded['pins'][name]
        assert raw == base64.b64decode(expanded['files'][name], validate=True)
        if name in OVERLAYS:
            expected = subprocess.check_output(['git', 'show', bp['controller_commit'] + ':' + name], cwd=repo)
            assert raw == expected
            source_pins[name] = pin
        elif name not in {'spec.json', 'reference.json'}:
            assert raw == base64.b64decode(original['files'][name], validate=True)
    for name, encoded in expanded['files'].items():
        assert hashlib.sha256(base64.b64decode(encoded, validate=True)).hexdigest() == expanded['pins'][name]
    spec = json.loads(base64.b64decode(public['files']['spec.json'], validate=True))
    raw_training_spec = json.loads((repo / bp['training_launch']).parent.joinpath('collected/g1-spec.json').read_text())
    assert {k: v for k, v in spec.items() if k != 'controller'} == {k: v for k, v in raw_training_spec.items() if k != 'controller'}
    assert spec == checked_public(repo, a152) == public_pre['checkpoint_spec'] == a152_pre['checkpoint_spec']
    assert public['g1_checkpoint'] == a152['g1_checkpoint'] == checkpoint['binding']
    assert public['v26_flags'] == a152['v26_flags'] == bp['requested_flags']
    assert all(spec['controller'][k] is v for k, v in bp['requested_flags'].items())
    assert spec['controller']['max_recovery_calls'] == bp['max_recovery_calls'] == 3
    assert spec['alpha'] == 1 and public['hard_wall_seconds'] == 11520 and a152['hard_wall_seconds'] == 5400
    assert public_pre['samples'] == 634 and a152_pre['samples'] == 152
    assert a152['g1_matched_parent_job'] == bp['matched_parent_job']
    assert sha(repo / bp['evaluation_asset']) == bp['evaluation_asset_sha256']
    for plan in (public, a152):
        assert plan['training'] is False
        assert not any('scoring' in n or n.startswith('pools/') for n in plan['pins'])
    for i, manifest in enumerate(bp['input_manifests']):
        shard = public if i == 0 else public['paired_shard']
        assert sha(repo / manifest) == shard['input_manifest_sha256']
    report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
              'verdict': 'GO', 'arm': bp['arm'], 'scope': 'Immutable public/A152 plans only; fresh live quota and inventory required before each GPU push.',
              'checkpoint_report_sha256': sha(c_path), 'public_plan_sha256': sha(paths[0] / 'plan.local.json'),
              'a152_plan_sha256': sha(paths[1] / 'plan.local.json'), 'public_files_rehashed': len(public['files']),
              'A152_files_rehashed': len(expanded['files']), 'source_overlay_sha256': source_pins,
              'matched_parent_job': bp['matched_parent_job'], 'controller_commit': bp['controller_commit'],
              'flags': bp['requested_flags'], 'max_recovery_calls': 3,
              'public_samples': 634, 'A152_samples': 152, 'new_GPU_jobs': 0,
              'producer_metrics_read': False, 'script_sha256': sha(Path(__file__))}
    out = repo / f'outputs/handoff/v22/C/v27C-g1{arm}-final-plans.json'
    assert not out.exists()
    atomic_json(out, report)
    print(json.dumps({k: report[k] for k in ('verdict', 'arm', 'public_files_rehashed', 'A152_files_rehashed')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arm', choices=list('abcdefg'))
    review(parser.parse_args().arm)
