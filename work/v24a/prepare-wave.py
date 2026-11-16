"""Prepare an authorized W2a continuation after exact final parent collection."""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['.worktrees/train/scripts', '.worktrees/train/src', 'work/v22']
from friday_public_asr import resolve
from lifemate.run_io import atomic_json
from v24_mining_prepare import file_sha
from v24_wave_prepare import prepare


def load(path):
    return json.loads(Path(path).read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arm', choices=['F4syn-c', 'F5-c', 'F4-c', 'F5-S50', 'F5syn-c'])
    args = parser.parse_args()
    bus = Path('outputs/handoff/v22')
    entry = load(bus / 'v24A-W2a-plan.json')['arms'][args.arm]
    finish_by = '2026-11-15T' + {
        'F4syn-c': '02:00:00', 'F5-c': '04:00:00', 'F4-c': '04:00:00',
        'F5-S50': '04:15:00', 'F5syn-c': '07:00:00',
    }[args.arm] + '+07:00'
    collected = Path('outputs/kaggle') / entry['parent_job'] / 'collected'
    if not (collected / 'collection.json').exists():
        print(json.dumps({'arm': args.arm, 'status': 'WAITING_FOR_FINAL_COLLECTION', 'gpu_jobs_launched': 0}))
        return
    manifest_path = bus / 'v24A-W2a-inputs.json'
    manifest = load(manifest_path) if manifest_path.exists() else {'session': 'A', 'authority': 'v24-A V2', 'arms': {}}
    if args.arm in manifest['arms']:
        print(json.dumps({'arm': args.arm, 'status': manifest['arms'][args.arm]['status'], 'reused': True}))
        return
    parent_path = Path(entry['parent_plan'])
    assert file_sha(parent_path) == entry['parent_plan_sha256']
    assert file_sha(entry['evaluation_asr_snapshot']) == entry['evaluation_asr_snapshot_sha256']
    selected = load(entry['evaluation_asr_snapshot'])
    asr = resolve({'asr_for_eval': selected})
    parent = load(parent_path)
    assert parent['config']['evaluation_spec']['asr_sha256'] == asr['pins']
    claims = load('outputs/handoff/kaggle-claims.json')['claims']
    claim = next(c for c in claims if c['job'] == entry['parent_job'])
    assert claim['session'] in {'V23A', 'V24A'} and claim['status'] in {'done', 'failed'}
    job = entry['job']
    assert not any(c['job'] == job for c in claims)
    shared = Path('work/v24a/shared-assets')
    out = Path('kaggle/jobs') / job
    report = prepare(Path.cwd(), parent_path, collected, shared, out, args.arm,
                     resample='work/v24a/w2a-resample' if 'syn' in args.arm or args.arm == 'F5-S50' else None,
                     finish_by=finish_by)
    plan = load(out / 'plan.local.json')
    record = {'job': job, 'account': entry['account'], 'parent_job': entry['parent_job'],
              'parent_plan_sha256': entry['parent_plan_sha256'],
              'control_sha256': report['plan_sha256'], 'resume': plan['resume'],
              'status': 'LOCAL_PREPARED', 'dataset_sources': [], 'asr_shared_assets': str(shared),
              'asr_selected_record': selected, 'asr_source': asr['source'],
              'wave_pilot': plan['config']['wave_pilot'], 'hard_wall_seconds': plan['hard_wall_seconds'],
              'calendar_deadline': finish_by,
              'prepared_at': datetime.now().astimezone().isoformat()}
    manifest['arms'][args.arm] = record
    atomic_json(manifest_path, manifest)
    print(json.dumps({'arm': args.arm, 'job': job, 'status': 'LOCAL_PREPARED',
                      'pilot_sources': 720, 'cap_hours': 9, 'gpu_jobs_launched': 0}))


if __name__ == '__main__':
    main()
