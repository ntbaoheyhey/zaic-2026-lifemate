"""Prepare the next authorized Friday-arm segment from collected exact receipts."""
import argparse
import copy
import datetime
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from v22_continue import prepare
from v22_training import sha

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('arm', choices=['F4', 'D4', 'F3', 'D3', 'F5', 'F4s'])
a = p.parse_args()
bus = Path('outputs/handoff/v22')
load = lambda path: json.loads(Path(path).read_text())
manifest_path = bus / 'A7-friday-inputs.json'
manifest = load(manifest_path)
record = manifest['arms'][a.arm]
parent = record['job']
segment = record.get('segment_index', 1) + 1
assert segment == 2, 'v23 permits only the exact second Friday segment'
claims = load('outputs/handoff/kaggle-claims.json')['claims']
claim = next(c for c in claims if c['job'] == parent)
assert claim['session'] in {'V22A', 'V23A'} and claim['account'] == record['account']
assert claim['status'] in {'done', 'failed'}
collected = Path('outputs/kaggle') / parent / 'collected'
collection = load(collected / 'collection.json')
assert collection['job'] == parent and collection['weights_downloaded'] is False
for name in ('fit/latest.json', 'wall-result.json'):
    assert sha(collected / name) == collection['files_sha256'][name]
checkpoint = load(collected / 'fit/latest.json')['checkpoint']
for name in ('training.json', 'resume-receipt.json'):
    relative = f'fit/checkpoints/{checkpoint}/{name}'
    assert sha(collected / relative) == collection['files_sha256'][relative]
job = f'v22a-{a.arm.lower()}-seg{segment:02d}'
output = Path('kaggle/jobs') / job
assert not output.exists() and not any(c['job'] == job for c in claims)
parent_plan = Path('kaggle/jobs') / parent / 'plan.local.json'
selected=load(bus/'B2A.json')['asr_final']
shared=Path('work/v22/wpm-eval/shared-assets');shared.mkdir(parents=True,exist_ok=True)
for directory in ('work/v22/wave1/shared-assets','work/v22/wave1-batched/shared-assets','work/v22/wave1-crossfit/shared-assets'):
    for source in Path(directory).glob('*.zlib'):
        target=shared/source.name
        if not target.exists():os.link(source,target)
        else:assert sha(source)==sha(target)
options={}
if selected['name']!='ASR2':
    pinned=Path('work/v22/wpm-eval')/('asr-eval-'+selected['files_sha256']['config.json'][:16]+'.json')
    pinned.write_text(json.dumps(selected,indent=2)+'\n')
    options={'asr_record':pinned,'asr_metadata':selected['metadata_path'],'shared_inputs':shared}
# v23: exact resumes retain their original training pools, even when W-PM is READY.
pre = prepare(parent_plan, collected, output, **options)
old_plan, new_plan = load(parent_plan), load(output / 'plan.local.json')
for name in ('arm', 'planned_updates'):
    assert new_plan['config'][name] == old_plan['config'][name]
assert new_plan['config']['pool_pins'] == old_plan['config']['pool_pins']
history = copy.deepcopy(record.get('segments', []))
history.append({k: record[k] for k in (
    'job', 'account', 'control_sha256', 'status', 'dataset_sources'
)})
record.update(
    job=job, parent_job=parent, segment_index=segment, segments=history,
    status='LOCAL_FRIDAY_PREPARED',
    preflight=str(output / 'cpu-preflight.json'),
    control_sha256=pre['plan_sha256'],
    resume=pre['resume'], charged_seconds=pre['charged_seconds'],
    asr_shared_assets=str(shared), asr_name=new_plan['config']['asr_name'],
    noisy_pool_transition=pre.get('noisy_pool_transition'),
    next_action='Upload private control, verify parent access, exact resume on the same account after the authorized reset',
)
for name in ('submitted_at', 'expected_end'):
    record.pop(name, None)
manifest['updated_at'] = datetime.datetime.now().astimezone().isoformat()
temporary = manifest_path.with_suffix('.tmp')
temporary.write_text(json.dumps(manifest, indent=2) + '\n')
temporary.replace(manifest_path)
print(json.dumps({
    'arm': a.arm, 'job': job, 'account': record['account'],
    'segment': segment, 'next_position': pre['resume']['next_position'],
    'planned_updates': new_plan['config']['planned_updates'],
    'charged_seconds': pre['charged_seconds'],
    'hard_wall_seconds': new_plan['hard_wall_seconds'],
    'gpu_jobs_launched': 0,
}))
