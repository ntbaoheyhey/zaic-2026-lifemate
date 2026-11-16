"""Bind only the two B4-authorized middle records; never load model tensors."""
import argparse
import copy
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT / name) for name in ('scripts', 'src')]

from v26a_kaggle import current_review, sealed
from v26a_public import checkpoint_evidence
from v26a_score import checked_collection
from v26a_training_plan import load, sha

from lifemate.run_io import atomic_json

JOB = 'v26a-g1d-final-01'
CURSORS = (720, 1080)


def finite(value):
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, dict):
        return all(finite(item) for item in value.values())
    if isinstance(value, list):
        return all(finite(item) for item in value)
    return True


def contract(binding):
    count = binding.get('sources_seen')
    return (type(count) is int and count in CURSORS
            and binding.get('job') == JOB and binding.get('arm') == 'G1d'
            and binding.get('mode') == 'retained'
            and binding.get('prefix') == f'fit/checkpoints/c{count:08d}'
            and binding.get('retained_from_complete_sources') == 2600)


def select(count, spec, binding, plan, record, provenance, finished, record_sha, provenance_sha):
    """Keep the c1440 provenance invariants, scoped to exact B4 positions."""
    state = record['state']
    expected = {'sources_seen': count, 'cursor': count, 'epoch': 0,
                'updates': count // 4, 'attempted_updates': count // 4, 'skips': 0}
    pins = record['adapter_sha256']
    if (type(count) is not int or count not in CURSORS
            or binding.get('job') != JOB or binding.get('arm') != 'G1d'
            or binding.get('mode') != 'continuation' or binding.get('sources_seen') != 2600
            or plan['job'] != JOB or plan['mode'] != 'continuation'
            or plan['config']['arm_name'] != 'G1d'
            or plan['init_spec']['job'] != 'v22a-f5-seg02-r02'
            or spec['job'] != JOB or provenance['job'] != JOB
            or provenance['file_pins'] != plan['pins']
            or provenance['g1_review'] != plan['g1_review']
            or provenance['base_pins'] != spec['base_sha256']
            or any(type(state[key]) is not int or state[key] != value for key, value in expected.items())
            or state['nonfinite_loss'] is not False or state['nonfinite_gradient'] is not False
            or not finite(record) or not finite(finished)
            or finished['stop'] != 'epochs-complete'
            or finished['state']['sources_seen'] != 2600 or finished['state']['epoch'] != 1
            or finished['state']['nonfinite_loss'] is not False
            or finished['state']['nonfinite_gradient'] is not False
            or state['fingerprint'] != finished['state']['fingerprint']
            or not 0 < state['training_seconds'] <= finished['state']['training_seconds']
            or record['epoch_end'] is not False or record['final_all_data'] is not True
            or not {'adapter_model.safetensors', 'adapter_config.json'} <= pins.keys()
            or not all(isinstance(pin, str) and re.fullmatch(r'[0-9a-f]{64}', pin) for pin in pins.values())):
        raise ValueError('Require exact finite B4 middle record from completed F5-init G1d')
    selected = copy.deepcopy(spec)
    selected.update(adapter_sha256=pins, checkpoint_record_sha256=record_sha,
                    training_provenance_sha256=provenance_sha)
    retained = copy.deepcopy(binding)
    retained.update(mode='retained', sources_seen=count, prefix=f'fit/checkpoints/c{count:08d}',
                    checkpoint_record_sha256=record_sha, training_provenance_sha256=provenance_sha,
                    retained_from_complete_sources=2600)
    retained.pop('spec_sha256')
    return selected, retained


def raw_inputs(repo, count):
    if type(count) is not int or count not in CURSORS:
        raise ValueError('Only B4 c720 and c1080 are authorized')
    repo = Path(repo)
    directory = repo / 'outputs/kaggle' / JOB
    plan, pre, _ = sealed(directory / 'launch')
    current_review(repo, plan)
    collected = directory / 'collected'
    receipt = checked_collection(collected, JOB)
    claim = next(row for row in load(repo / 'outputs/handoff/kaggle-claims.json')['claims'] if row['job'] == JOB)
    if (claim['status'] != 'done' or claim['last_remote_status'] != 'COMPLETE'
            or receipt['kernel_slug'] != claim['kernel_slug']
            or receipt['notebook_version'] != claim['notebook_version'] or claim['notebook_version'] != 1):
        raise ValueError('Completed source claim/version binding changed')
    spec, binding = checkpoint_evidence(plan, collected, receipt)
    prefix = f'fit/checkpoints/c{count:08d}'
    names = [prefix + '/' + name for name in ('training.json', 'input-provenance.json')]
    if any(name not in receipt['files_sha256'] or sha(collected / name) != receipt['files_sha256'][name] for name in names):
        raise ValueError('Retained raw records are missing or changed')
    return {'plan': plan, 'pre': pre, 'receipt': receipt, 'spec': spec, 'binding': binding,
            'record': load(collected / names[0]), 'provenance': load(collected / names[1]),
            'finished': load(collected / 'fit/training-finished.json'),
            'record_sha': sha(collected / names[0]), 'provenance_sha': sha(collected / names[1]),
            'collected': collected}


def evidence(repo, count):
    raw = raw_inputs(repo, count)
    spec, binding = select(count, *(raw[key] for key in (
        'spec', 'binding', 'plan', 'record', 'provenance', 'finished', 'record_sha', 'provenance_sha')))
    binding['source_plan_sha256'] = raw['pre']['plan_sha256']
    return spec, binding


def produce(count):
    target = HERE / 'retained' / f'c{count:08d}' / 'producer.json'
    if target.exists():
        raise ValueError('Preserve prior producer evidence')
    spec, binding = evidence(ROOT, count)
    record = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
              'status': 'BOUND_AWAIT_CHECKER', 'job': JOB, 'spec': spec, 'binding': binding,
              'selection': 'B4-authorized retained position; no new training or public-derived selection',
              'source_sha256': sha(__file__), 'GPU_started': False, 'weights_downloaded': False}
    atomic_json(target, record)
    print(json.dumps({'sources_seen': count, 'status': record['status']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('count', type=int, choices=CURSORS)
    produce(parser.parse_args().count)
