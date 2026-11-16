"""Independent raw audit for B4 retained bindings; no producer-derived metrics."""
import argparse
import copy
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from retained_middle import (
    CURSORS,
    HERE,
    JOB,
    ROOT,
    atomic_json,
    finite,
    load,
    raw_inputs,
    sha,
)


def check(count):
    target = ROOT / f'outputs/handoff/v22/C/v27C-v27lb-g1d-c{count}-checkpoint.json'
    if target.exists():
        raise ValueError('Preserve prior independent review')
    raw = raw_inputs(ROOT, count)
    state = raw['record']['state']
    final = raw['finished']
    plan = raw['plan']
    assert count in CURSORS and type(count) is int
    assert plan['job'] == JOB and plan['mode'] == 'continuation'
    assert plan['config']['arm_name'] == 'G1d' and plan['init_spec']['job'] == 'v22a-f5-seg02-r02'
    assert raw['binding']['mode'] == 'continuation' and raw['binding']['sources_seen'] == 2600
    assert raw['binding']['arm'] == 'G1d' and raw['binding']['job'] == JOB
    assert raw['spec']['job'] == JOB
    assert final['stop'] == 'epochs-complete' and final['state']['epoch'] == 1
    assert final['state']['sources_seen'] == 2600 and finite(final) and finite(raw['record'])
    assert not final['state']['nonfinite_loss'] and not final['state']['nonfinite_gradient']
    assert final['state']['attempted_updates'] == final['state']['updates'] + final['state']['skips']
    assert state['epoch'] == 0 and state['sources_seen'] == state['cursor'] == count
    assert state['updates'] == state['attempted_updates'] == count // 4 and state['skips'] == 0
    assert state['nonfinite_loss'] is False and state['nonfinite_gradient'] is False
    assert state['fingerprint'] == final['state']['fingerprint']
    assert 0 < state['training_seconds'] <= final['state']['training_seconds']
    assert raw['record']['epoch_end'] is False and raw['record']['final_all_data'] is True
    prov = raw['provenance']
    assert prov['job'] == JOB and prov['file_pins'] == plan['pins'] and prov['g1_review'] == plan['g1_review']
    assert prov['base_pins'] == raw['spec']['base_sha256']
    adapters = raw['record']['adapter_sha256']
    assert {'adapter_config.json', 'adapter_model.safetensors'} <= adapters.keys()
    assert all(re.fullmatch(r'[0-9a-f]{64}', value) for value in adapters.values())
    logs = [name for name in raw['receipt']['files_sha256'] if re.fullmatch(r'fit/training-from-[0-9]+[.]jsonl', name)]
    assert len(logs) == 1
    rows = [json.loads(line) for line in (raw['collected'] / logs[0]).read_text().splitlines() if line.strip()]
    assert rows and finite(rows)
    last = plan['resume']['next_position']['sources_seen']
    sources, reached = [], False
    for row in rows:
        assert row['sources_seen'] == last + len(row['sources'])
        assert len(row['sources']) == len(row['losses']) and type(row['skipped']) is bool
        sources.extend(row['sources'])
        last = row['sources_seen']
        if last <= count:
            assert row['skipped'] is False
        if last == count:
            reached = True
    assert reached and last == 2600 and len(sources) == len(set(sources))
    assert len(sources) == 2600 - plan['resume']['next_position']['sources_seen']
    spec = copy.deepcopy(raw['spec'])
    spec['adapter_sha256'] = adapters
    spec['checkpoint_record_sha256'] = raw['record_sha']
    spec['training_provenance_sha256'] = raw['provenance_sha']
    binding = copy.deepcopy(raw['binding'])
    del binding['spec_sha256']
    binding.update(mode='retained', sources_seen=count, prefix=f'fit/checkpoints/c{count:08d}',
                   checkpoint_record_sha256=raw['record_sha'], training_provenance_sha256=raw['provenance_sha'],
                   retained_from_complete_sources=2600, source_plan_sha256=raw['pre']['plan_sha256'])
    # Compare only after the independent raw derivation and training-log audit.
    produced_path = HERE / 'retained' / f'c{count:08d}' / 'producer.json'
    produced = load(produced_path)
    assert produced['status'] == 'BOUND_AWAIT_CHECKER'
    assert produced['source_sha256'] == sha(HERE / 'retained_middle.py')
    assert produced['spec'] == spec and produced['binding'] == binding
    record = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
              'job': JOB, 'arm': 'G1d', 'spec': spec, 'binding': binding,
              'sources_seen': count, 'updates': state['updates'], 'skips': 0,
              'segment_sources_recounted': len(sources), 'raw_training_log_sha256': sha(raw['collected'] / logs[0]),
              'producer_sha256': sha(produced_path), 'source_sha256': sha(__file__),
              'producer_metrics_read': False, 'producer_binding_compared_after_raw_derivation': True,
              'scope': 'Retained source metadata binding only; no tensor rehash, A152, public, plan or launch GO.',
              'GPU_started': False, 'weights_downloaded': False}
    atomic_json(target, record)
    print(json.dumps({key: record[key] for key in ('verdict', 'sources_seen', 'updates', 'skips')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('count', type=int, choices=CURSORS)
    check(parser.parse_args().count)
