"""Reconstruct raw c1440/c360 and verify both sealed B public/A152 plans."""
import argparse
import base64
import copy
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).parent
sys.path[:0] = [str(ROOT / p) for p in ('scripts', 'src')]
import v27a_final_a152
from soup_contract import installed as soup_installed
from transport import installed as transport_installed
from transport import sealed_b
from v22_assets import expand_assets
from v26a_kaggle import current_review, sealed
from v26a_measure import OVERLAYS
from v26a_public import checkpoint_evidence, passed_pilot_checkpoint
from v26a_score import checked_collection, score
from v26a_training_plan import load, sha

from lifemate.run_io import atomic_json


def main(attempt):
    job = 'v27lb-soup-g1d-first-c1440-public-01'
    stage = HERE / 'checker' / f'first-middle-r{attempt:02d}'
    assert not stage.exists()
    stage.mkdir(parents=True)
    public_path = ROOT / 'outputs/kaggle' / job / 'launch'
    a152_path = public_path.parent.parent / job.replace('-public-', '-a152-') / 'launch'
    public, pp, _ = sealed_b(public_path)
    a152, ap, _ = sealed_b(a152_path)
    spec = json.loads(base64.b64decode(public['files']['spec.json'], validate=True))
    source_path = ROOT / 'outputs/kaggle/v26a-g1d-final-01'
    training, tp, _ = sealed(source_path / 'launch')
    raw = source_path / 'collected'
    collection = checked_collection(raw, training['job'])
    final_spec, final_binding = checkpoint_evidence(training, raw, collection)
    record_path = raw / 'fit/checkpoints/c00001440/training.json'
    provenance_path = record_path.with_name('input-provenance.json')
    record, provenance = load(record_path), load(provenance_path)
    state, end = record['state'], load(raw / 'fit/training-finished.json')['state']
    assert [state[k] for k in ('epoch', 'cursor', 'sources_seen', 'updates', 'attempted_updates', 'skips')] == [0, 1440, 1440, 360, 360, 0]
    assert state['nonfinite_loss'] is False and state['nonfinite_gradient'] is False
    assert state['fingerprint'] == end['fingerprint']
    assert 0 < state['training_seconds'] <= end['training_seconds']
    assert record['epoch_end'] is False and record['final_all_data'] is True
    assert provenance['job'] == training['job'] and provenance['file_pins'] == training['pins']
    assert provenance['g1_review'] == training['g1_review'] and provenance['base_pins'] == final_spec['base_sha256']
    middle_spec = copy.deepcopy(final_spec)
    middle_spec.update(adapter_sha256=record['adapter_sha256'], checkpoint_record_sha256=sha(record_path),
                       training_provenance_sha256=sha(provenance_path))
    middle_binding = copy.deepcopy(final_binding)
    middle_binding.update(mode='retained', sources_seen=1440, prefix='fit/checkpoints/c00001440',
                          checkpoint_record_sha256=sha(record_path), training_provenance_sha256=sha(provenance_path),
                          retained_from_complete_sources=2600, source_plan_sha256=tp['plan_sha256'])
    middle_binding.pop('spec_sha256')
    assert public['g1_checkpoint'] == a152['g1_checkpoint'] == middle_binding
    first_path = ROOT / 'outputs/kaggle/v26a-g1d-pilot-03'
    first, _, _ = sealed(first_path / 'launch')
    first_raw = first_path / 'collected'
    first_collection = checked_collection(first_raw, first['job'])
    data = Path.home() / 'Downloads/train+public_test'
    evaluation = ROOT / 'work/v27/checker/evaluation'
    parent_score, pilot_score = stage / 'parent.json', stage / 'pilot.json'
    score(ROOT, 'v26a-f5-date-a152-01', data, evaluation, parent_score)
    score(ROOT, first['job'], data, evaluation, pilot_score, parent_score=parent_score)
    gate = passed_pilot_checkpoint(ROOT, first, pilot_score, parent_score)
    first_spec, first_binding = checkpoint_evidence(first, first_raw, first_collection, verified_gate=gate)
    assert training['init_spec'] == first['init_spec']
    assert gate['verdict'] == 'PASS' and gate['sources_seen'] == 360
    original, _, _ = sealed(ROOT / 'outputs/kaggle/v26a-g1d-c1440-public-01/launch')
    frozen = json.loads(base64.b64decode(original['files']['spec.json']))['controller']
    middle_spec['controller'] = frozen
    first_spec['controller'] = frozen
    expected = copy.deepcopy(middle_spec)
    expected['soup'] = {'method': 'uniform-merged-weights', 'coefficients': [0.5, 0.5], 'second': first_spec}
    assert spec == expected == pp['checkpoint_spec'] == ap['checkpoint_spec']
    with transport_installed(), soup_installed():
        current_review(ROOT, public)
        current_review(ROOT, a152)
        assert v27a_final_a152.checked_public(ROOT, a152) == expected
    assert a152['g1_matched_parent_job'] == 'v26d-f5-a152-recovery-date-v27-01'
    expanded = expand_assets(a152, a152_path.parent / 'shared-assets')
    for plan in (public, expanded):
        assert plan['session'] == 'V27LB' and plan['v27lb_authorization'] == 'USER-APPROVED v27.9-B4'
        assert plan['training'] is False and plan['finish_by'] == '2026-11-16T16:00:00+07:00'
        assert not any('scoring' in n or n.startswith('pools/') for n in plan['pins'])
        for name, encoded in plan['files'].items():
            assert hashlib.sha256(base64.b64decode(encoded, validate=True)).hexdigest() == plan['pins'][name]
    for name, encoded in original['files'].items():
        if name not in {'spec.json', 'reference.json'}:
            assert public['files'][name] == encoded
    assert all(expanded['files'][name] == encoded for name, encoded in public['files'].items())
    assert expanded['files']['scripts/v26a_a152_worker.py'] == base64.b64encode((ROOT / 'scripts/v26a_a152_worker.py').read_bytes()).decode()
    for name in OVERLAYS:
        frozen_bytes = subprocess.check_output(['git', 'show', '453ae9f1:' + name], cwd=ROOT)
        assert base64.b64decode(public['files'][name]) == frozen_bytes
    assert (public_path / 'input/public-worker.py').read_bytes() == (ROOT / 'outputs/kaggle/v26a-g1d-c1440-public-01/launch/input/public-worker.py').read_bytes()
    assert public['authorization'] == public['paired_shard']['authorization'] == original['authorization']
    assert public['paired_shard']['files'] == public['files']
    assert public['paired_shard']['g1_soup'] == public['g1_soup'] == a152['g1_soup']
    assert public['hard_wall_seconds'] == 11520 and a152['hard_wall_seconds'] == 5400
    assert pp['samples'] == 634 and ap['samples'] == 152
    target = ROOT / 'outputs/handoff/v22/C' / f'v27C-v27lb-first-c1440-plans-r{attempt:02d}.json'
    assert not target.exists()
    report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
              'scope': 'Raw c1440/c360 lineage and exact uniform public/A152 transport; fresh admission still required.',
              'public_job': job, 'a152_job': a152['job'],
              'public_plan_sha256': sha(public_path / 'plan.local.json'), 'a152_plan_sha256': sha(a152_path / 'plan.local.json'),
              'public_preflight_sha256': sha(public_path / 'cpu-preflight.json'), 'a152_preflight_sha256': sha(a152_path / 'cpu-preflight.json'),
              'raw_middle_binding': middle_binding, 'raw_first_binding': first_binding,
              'pilot_raw_sha256': sha(pilot_score), 'parent_raw_sha256': sha(parent_score),
              'public_files_rehashed': len(public['files']), 'A152_files_rehashed': len(expanded['files']),
              'coefficients': [0.5, 0.5], 'producer_metrics_read': False,
              'host_contract_sha256': sha(HERE / 'soup_contract.py'), 'transport_sha256': sha(HERE / 'transport.py'),
              'checker_source_sha256': sha(Path(__file__)), 'learn': 'research/lifemate/v27-LEARN-B.md'}
    atomic_json(target, report)
    print(json.dumps({k: report[k] for k in ('verdict', 'public_job', 'a152_job', 'public_files_rehashed', 'A152_files_rehashed')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt', type=int, default=1)
    main(parser.parse_args().attempt)
