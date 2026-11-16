"""Re-derive final G1 checkpoint identity from terminal raw training evidence."""
import argparse
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(repo / 'scripts'), str(repo / 'src')]
from v26a_kaggle import current_review, sealed
from v26a_public import checkpoint_evidence
from v26a_score import checked_collection
from v26a_training_plan import sha
from lifemate.run_io import atomic_json


def finite(value):
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, dict):
        return all(finite(v) for v in value.values())
    if isinstance(value, list):
        return all(finite(v) for v in value)
    return True


def review(arm):
    blueprint = repo / f'work/v27/final-wave/{arm}.json'
    bp = json.loads(blueprint.read_text())
    launch = repo / bp['training_launch']
    collected = launch.parent / 'collected'
    if not (collected / 'collection.json').exists():
        print(json.dumps({'arm': arm, 'status': 'AWAIT_TERMINAL_COLLECTION', 'GO': False}))
        return
    target = repo / f'outputs/handoff/v22/C/v27C-g1{arm}-final-checkpoint.json'
    assert not target.exists(), 'Preserve the prior checkpoint review'
    plan, pre, _ = sealed(launch)
    assert sha(launch / 'plan.local.json') == bp['training_plan_sha256']
    current_review(repo, plan)
    receipt = checked_collection(collected, plan['job'])
    claim = next(c for c in json.loads((repo / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
                 if c['job'] == plan['job'])
    assert claim['status'] == 'done' and claim['last_remote_status'] == 'COMPLETE'
    assert receipt['kernel_slug'] == claim['kernel_slug'] and receipt['notebook_version'] == claim['notebook_version'] == 1
    spec, binding = checkpoint_evidence(plan, collected, receipt)
    assert binding['mode'] == 'continuation' and binding['sources_seen'] == 2600
    finished = json.loads((collected / 'fit/training-finished.json').read_text())
    state = finished['state']
    assert finished['stop'] == 'epochs-complete' and state['epoch'] == 1
    assert finite(finished) and not state['nonfinite_loss'] and not state['nonfinite_gradient']
    assert state['attempted_updates'] == state['updates'] + state['skips']
    before = plan['resume']['next_position']['sources_seen']
    logs = [n for n in receipt['files_sha256'] if re.fullmatch(r'fit/training-from-[0-9]+[.]jsonl', n)]
    assert len(logs) == 1
    rows = [json.loads(line) for line in (collected / logs[0]).read_text().splitlines() if line.strip()]
    assert rows and finite(rows)
    seen_sources, last_count = [], before
    for row in rows:
        assert row['sources_seen'] == last_count + len(row['sources'])
        assert len(row['sources']) == len(row['losses'])
        assert type(row['skipped']) is bool
        seen_sources.extend(row['sources'])
        last_count = row['sources_seen']
    assert last_count == 2600 and len(seen_sources) == 2600 - before
    assert len(set(seen_sources)) == len(seen_sources)
    assert all(re.fullmatch(r'[0-9a-f]{64}', pin) for pin in spec['adapter_sha256'].values())
    binding['source_plan_sha256'] = pre['plan_sha256']
    report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
              'verdict': 'GO', 'arm': bp['arm'], 'job': plan['job'],
              'scope': 'Complete2600-source finite final checkpoint identity; no public delivery or score approval.',
              'binding': binding, 'sources_before': before, 'sources_seen': 2600,
              'updates': state['updates'], 'attempted_updates': state['attempted_updates'],
              'skips': state['skips'], 'segment_skips': sum(row['skipped'] for row in rows),
              'segment_sources_recounted': len(seen_sources), 'nonfinite': False,
              'adapter_sha256': spec['adapter_sha256'],
              'blueprint_sha256': sha(blueprint), 'script_sha256': sha(Path(__file__)),
              'training_plan_sha256': sha(launch / 'plan.local.json'),
              'collection_sha256': sha(collected / 'collection.json'),
              'producer_metrics_read': False, 'weights_downloaded': False}
    atomic_json(target, report)
    print(json.dumps({k: report[k] for k in ('verdict', 'arm', 'sources_seen', 'updates', 'skips')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arm', choices=list('abcdefg'))
    review(parser.parse_args().arm)
