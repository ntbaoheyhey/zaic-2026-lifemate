"""Record the exact failed final epoch; never authorize inference or a retry."""
import argparse
import base64
import hashlib
import json
import math
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BUS = ROOT / 'outputs/handoff/v22'
JOB = 'v26a-g1g-final-01'


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def derive():
    directory = ROOT / 'outputs/kaggle' / JOB
    col = directory / 'collected'
    receipt = load(col / 'collection.json')
    assert receipt['job'] == JOB and receipt['remote_status'] == 'ERROR'
    assert receipt['weights_downloaded'] is False
    for name, pin in receipt['files_sha256'].items():
        path = (col / name).resolve()
        assert path.is_relative_to(col.resolve()) and sha(path) == pin
    blueprint = load(ROOT / 'work/v27/final-wave/g.json')
    plan = load(directory / 'launch/plan.local.json')
    assert sha(directory / 'launch/plan.local.json') == blueprint['training_plan_sha256']
    assert plan['job'] == JOB and plan['mode'] == 'continuation'
    assert plan['resume']['next_position']['sources_seen'] == 284
    asset = next(item for item in plan['external_assets']
                 if item['name'].startswith('v22-assets-code-'))
    bundle = directory / 'shared-assets' / asset['name']
    assert Path(asset['name']).name == asset['name'] and sha(bundle) == asset['sha256']
    files = json.loads(zlib.decompress(bundle.read_bytes()))
    sources = {}
    for name in ('scripts/v26a_training_worker.py', 'scripts/v22_training.py'):
        data = base64.b64decode(files[name], validate=True)
        pin = hashlib.sha256(data).hexdigest()
        assert pin == plan['pins'][name]
        sources[name] = pin
    worker = base64.b64decode(files['scripts/v26a_training_worker.py'], validate=True).decode()
    assert 'G1 stopped for nonfinite arithmetic or incomplete final epoch' in worker
    finished = load(col / 'fit/training-finished.json')
    state = finished['state']
    assert finished['stop'] == 'segment-time-cap' and finished['eligible_for_A152'] is False
    assert state['epoch'] == 0 and state['cursor'] == state['sources_seen'] == 2072
    assert state['updates'] == state['attempted_updates'] == 518 and state['skips'] == 0
    assert state['nonfinite_loss'] is False and state['nonfinite_gradient'] is False
    record = load(col / 'fit/checkpoints/c00002072/training.json')
    assert record['state'] == state and record['epoch_end'] is False
    assert load(col / 'fit/latest.json')['checkpoint'] == 'c00002072'
    log = col / 'fit/training-from-00000284.jsonl'
    rows = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
    position, seen = 284, []
    for row in rows:
        assert row['sources_seen'] == position + len(row['sources'])
        assert len(row['sources']) == len(row['losses'])
        assert all(math.isfinite(loss) for loss in row['losses']) and row['skipped'] is False
        seen.extend(row['sources'])
        position = row['sources_seen']
    assert position == 2072 and len(seen) == len(set(seen)) == 1788
    wall = load(col / 'wall-result.json')
    assert wall['exit_code'] == 1 and wall['elapsed_seconds'] < wall['effective_budget_seconds']
    messages = load(col / 'zaic26-v26a-g1g-final-01.log')
    output = ''.join(row['data'] for row in messages)
    assert 'ValueError: G1 stopped for nonfinite arithmetic or incomplete final epoch' in output
    refusal = HERE / 'g1g-final-checkpoint-0106.log'
    assert 'Require a complete collection from this exact job' in refusal.read_text()
    return {'job': JOB, 'verdict': 'NO-GO', 'scope': 'Final checkpoint/inference only',
            'reason': 'Finite segment-time-cap before the required complete2600-source epoch',
            'sources_seen': position, 'sources_required': 2600, 'sources_remaining': 2600-position,
            'segment_sources_recounted': len(seen), 'updates': 518, 'skips': 0,
            'nonfinite': False, 'remote_status': 'ERROR', 'final_inference_allowed': False,
            'training_retry_launched': False, 'partial_checkpoint_approved': False,
            'collection_sha256': sha(col / 'collection.json'),
            'training_plan_sha256': blueprint['training_plan_sha256'],
            'frozen_source_sha256': sources, 'final_checker_refusal_sha256': sha(refusal),
            'diagnostic_source_sha256': sha(Path(__file__)), 'weights_downloaded': False}


def main(checker):
    report = derive()
    report.update(time=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
                  separate_checker=checker, producer_metrics_read=False)
    target = (BUS / 'C/v27C-v27lb-g1g-final-terminal-diagnosis.json' if checker
              else HERE / 'g1g-final-terminal-diagnosis.json')
    assert not target.exists()
    target.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('job', 'verdict', 'sources_seen', 'sources_remaining')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checker', action='store_true')
    main(parser.parse_args().checker)
