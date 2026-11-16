"""Check final-only public preparation with synthetic receipts and no network."""
import argparse
import base64
import copy
import json
import os
import runpy
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

repo = Path.cwd()
sys.path[:0] = [str(repo / '.worktrees/train/scripts'), str(repo / '.worktrees/train/src')]
from lifemate.run_io import atomic_json
from v22_training import fingerprint, sha
from v208_prepare_public import seal

prepare = runpy.run_path(str(repo / 'work/v24a/prepare-public.py'))['prepare']
calls = []


def staged(root, plan, spec, source, metadata, out, index, name, kind, cap):
    value = json.loads(spec.read_text())
    assert value['checkpoint_record'] == 'checkpoints/c00003007/training.json'
    assert value['soup']['second']['checkpoint_record'] == 'checkpoints/c00004009/training.json'
    (out / 'input').mkdir(parents=True)
    archive = out / 'input/public-input.tar.gz'
    archive.write_bytes(('fixture-only-' + str(index)).encode())
    files = {'spec.json': spec.read_bytes(), 'reference.json': json.dumps({'measurement_policy': 'v22-public-measurement'}).encode(), 'scripts/v208_public.py': b'# Fixture only'}
    payload = {'job': out.name, 'authorization': 'USER-APPROVED v22-A', 'training': False, 'promotion': False, 'mode': 'public-audio', 'hard_wall_seconds': cap, 'samples': 317, 'index': index, 'model': {}, 'packages': {}, 'input_archive_sha256': sha(archive), 'input_manifest_sha256': 'fixture-manifest-' + str(index), 'files': {n: base64.b64encode(b).decode() for n,b in files.items()}, 'pins': {n: __import__('hashlib').sha256(b).hexdigest() for n,b in files.items()}}
    pre = seal(payload, b'# Fixture only', out)
    calls.append((index, copy.deepcopy(value)))
    return pre


with tempfile.TemporaryDirectory(prefix='v24-public-fixture-') as temporary:
    os.chdir(temporary)
    try:
        bus = Path('outputs/handoff/v22')
        bus.mkdir(parents=True)
        frozen = Path('fixture-source/inference-source')
        (frozen / 'scripts').mkdir(parents=True)
        (frozen / 'scripts/fixture.py').write_text('# Fixture only\n')
        orchestration = Path('.worktrees/train/scripts/v208_public_worker.py')
        orchestration.parent.mkdir(parents=True)
        orchestration.write_bytes((repo / orchestration).read_bytes())
        (frozen / 'scripts/v208_public_worker.py').write_bytes(b'# Previous orchestration')
        atomic_json(frozen.parent / 'inference-source-pins.json', {n: sha(frozen / n) for n in ['scripts/fixture.py', 'scripts/v208_public_worker.py']})
        atomic_json(frozen.parent / 'source-receipt.json', {'validated_memory_repair_commit': '4166941f-fixture'})
        entries, claims = [], []
        for arm, seen in [('F4', 3007), ('F4s', 4009)]:
            job = 'fixture-' + arm.lower()
            cfg = {'job': job, 'arm': {'datasets': {}, 'seed': seen}, 'pool_pins': {'gold': 'fixture'},
                   'evaluation_spec': {'base_sha256': {'config.json': 'fixture'}, 'controller': {}}}
            plan = {'job': job, 'config': cfg, 'packages': {}}
            path = Path('outputs/kaggle') / job / 'launch/plan.local.json'
            atomic_json(path, plan)
            entries.append({'arm': arm, 'job': job, 'training_manifest': str(path),
                            'plan_sha256': sha(path), 'frozen_inference_source': str(frozen)})
            collected = path.parent.parent / 'collected'
            checkpoint = f'c{seen:08d}'
            folder = collected / 'fit/checkpoints' / checkpoint
            position = {'epoch': 1, 'cursor': 7, 'sources_seen': seen}
            signature = fingerprint(cfg['arm'], cfg['pool_pins'])
            atomic_json(collected / 'fit/latest.json', {**position, 'checkpoint': checkpoint})
            atomic_json(folder / 'training.json', {'state': {**position, 'fingerprint': signature},
                        'adapter_sha256': {'adapter_model.safetensors': 'remote-only'}})
            atomic_json(folder / 'resume-receipt.json', {'next_position': position, 'fingerprint': signature,
                        'files_sha256': {'training.json': sha(folder / 'training.json'),
                        'optimizer.pt': 'remote-only', 'adapter/adapter_model.safetensors': 'remote-only'}})
            atomic_json(collected / f'fit/evaluation-queue/{checkpoint}.json', {'final': True, 'sources_seen': seen})
            for target in [folder / 'input-provenance.json', collected / 'fit/input-provenance.json']:
                atomic_json(target, {'job': job})
            atomic_json(collected / 'collection.json', {'job': job, 'remote_status': 'COMPLETE',
                        'files_sha256': {p.relative_to(collected).as_posix(): sha(p) for p in collected.rglob('*.json')}})
            claims.append({'job': job, 'session': 'V23A', 'status': 'done'})
        atomic_json(bus / 'v24A-public-plan.json', {'jobs': entries, 'soup': {'parent_jobs': entries},
                    'eval_pairs': [['acc3', 'acc4']], 'eval_pool': ['acc3','acc4','acc6']})
        atomic_json(Path('outputs/handoff/kaggle-claims.json'), {'claims': claims})
        atomic_json(bus / 'B2A.json', {'asr_final': {'sha256': 'a' * 64}})
        asr = {'name': 'W-PL', 'kind': 'whisper', 'pins': {}, 'metadata': {}, 'source': {'kernel': 'fixture'}}
        args = argparse.Namespace(arm='soup-F4-F4s', pair=0, account='acc6', shard=None, root=Path('unused'))
        with patch.dict(prepare.__globals__, {'resolve': lambda _: asr, 'prepare_job': staged}):
            prepare(args)
            first = (bus / 'v24A-public-inputs.json').read_bytes()
            prepare(args)
            assert (bus / 'v24A-public-inputs.json').read_bytes() == first
            assert len(calls) == 2 and calls[0][1] == calls[1][1]
            assert [x[0] for x in calls] == [0, 1]
            item = next(iter(json.loads(first)['arms'].values()))
            assert item['paired_session'] and {r['account'] for r in item['shards']} == {'acc6'}
            assert len({r['job'] for r in item['shards']}) == 1
            assert {r['collection_subdir'] for r in item['shards']} == {'p0','p1'}
            queue = Path('outputs/kaggle/fixture-f4s/collected/fit/evaluation-queue/c00004009.json')
            atomic_json(queue, {'final': False, 'sources_seen': 4009})
            try:
                prepare(args)
                raise AssertionError('Changed final evidence was accepted')
            except ValueError as error:
                assert 'receipt changed' in str(error)
            Path('outputs/kaggle/fixture-f4s/collected/collection.json').unlink()
            assert prepare(args)['status'] == 'WAITING_FOR_FINAL_COLLECTION'
    finally:
        os.chdir(repo)
print(json.dumps({'status': 'PASS', 'same_final_specs_both_shards': True,
                  'soup_uses_both_finals': True, 'idempotent': True,
                  'rejects_changed_or_missing_final_evidence': True, 'gpu_jobs_launched': 0}))
