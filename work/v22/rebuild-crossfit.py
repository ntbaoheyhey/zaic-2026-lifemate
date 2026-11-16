"""Refresh only the two noisy pools from B's accepted, pinned crossfit file."""
import copy
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path[:0] = ['scripts', 'src']
from v22_data import digest, noisy_view, transcripts_for, validate_sources
from v20_train_core import render_trajectory
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json
from transformers import AutoTokenizer

repo = Path.cwd()
bus = repo / 'outputs/handoff/v22'
output = bus / 'datasets-crossfit-01'
old = json.loads((bus / 'datasets.json').read_text())
crossfit = json.loads((bus / 'B2A.json').read_text())['crossfit_transcripts']
assert crossfit['status'] == 'READY' and crossfit['source_disjoint']
assert not old['asr']['crossfit_ready'] and not output.exists()
assert (bus / 'A6.dropped').exists()
transcripts, provenance = transcripts_for(repo)
assert provenance['clips'] == crossfit['clips'] == 5036
assert list(provenance['files'].values()) == [crossfit['transcripts_sha256']]
assert all(text.strip() for text in transcripts.values())
raw = {r['id']: r for r in read_jsonl(Path.home() / 'Downloads/train+public_test/train/train.jsonl')}
gold_path = repo / old['pools']['GOLD_ALL']['messages']
assert digest(gold_path.read_bytes()) == old['pools']['GOLD_ALL']['messages_sha256']
gold = [r for r in read_jsonl(gold_path) if r['kind'] == 'gold']
assert len(gold) == len(raw) == crossfit['sources'] == 1545
assert {r['id'] for r in gold} == set(raw)
noisy = []
for row in gold:
    view = noisy_view(row, raw[row['id']], transcripts, provenance['name'])
    assert view is not None
    assert view['tools'] == row['tools']
    assert [m for m in view['messages'] if m['role'] != 'user'] == [m for m in row['messages'] if m['role'] != 'user']
    noisy.append(view)
excluded = set(old['excluded_ancestry'])
pools = {'NOISY_DEV': [r for r in noisy if r['parent_id'] not in excluded], 'NOISY_ALL': noisy}
tokenizer = AutoTokenizer.from_pretrained(bus.parent / 'v20/qwen3-tokenizer', local_files_only=True)
assert digest(tokenizer.chat_template.encode()) == old['template_sha256']
output.mkdir()
report = copy.deepcopy(old)
report['asr'] = provenance
report['crossfit_refresh'] = {
    'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'source_job': crossfit['job'],
    'transcripts_sha256': crossfit['transcripts_sha256'],
    'source_disjoint': True,
    'scope': 'Fresh unlaunched noisy arms and later wave2; exact Friday continuations retain Zipformer pins',
    'reused_pools': ['GOLD_DEV', 'GOLD_ALL', 'REPLAY_PUBLIC', 'REPLAY_MASKED'],
    'changed_pools': list(pools),
    'assistant_targets_and_tool_observations_unchanged': True,
    'gpu_jobs_launched': 0,
}
for name, rows in pools.items():
    validate_sources(rows, excluded, final_all_data=name.endswith('_ALL'))
    assert [r['id'] for r in rows] == old['pools'][name]['ids']
    folder = output / name
    folder.mkdir()
    messages, training = folder / 'messages.jsonl', folder / 'training.jsonl'
    messages.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
    maximum = 0
    with training.open('x') as stream:
        for row in rows:
            rendered = render_trajectory(row['messages'], row['tools'], tokenizer)
            maximum = max(maximum, len(rendered['input_ids']))
            value = {k: row[k] for k in ('id', 'parent_id', 'kind', 'function_masked')}
            value.update({k: rendered[k] for k in ('input_ids', 'labels', 'spans')})
            stream.write(json.dumps(value, separators=(',', ':')) + '\n')
    report['pools'][name] = {
        'rows': len(rows), 'kinds': dict(Counter(r['kind'] for r in rows)),
        'ids': [r['id'] for r in rows], 'max_tokens': maximum,
        'messages': str(messages.relative_to(repo)), 'training': str(training.relative_to(repo)),
        'messages_sha256': digest(messages.read_bytes()), 'training_sha256': digest(training.read_bytes()),
        'dev_eligible_rows': sum(r['parent_id'] not in excluded for r in rows),
    }
    atomic_json(output / 'progress.json', report)
    print(json.dumps({'pool': name, 'rows': len(rows), 'max_tokens': maximum, 'heldout_excluded': name == 'NOISY_DEV'}), flush=True)
for name in report['crossfit_refresh']['reused_pools']:
    assert report['pools'][name] == old['pools'][name]
    for field in ('messages', 'training'):
        assert digest((repo / old['pools'][name][field]).read_bytes()) == old['pools'][name][field + '_sha256']
atomic_json(output / 'datasets.json', report)
atomic_json(bus / 'datasets-before-crossfit.json', old)
atomic_json(bus / 'datasets.json', report)
print(json.dumps({'status': 'CROSSFIT_NOISY_POOLS_READY', 'training_test_rows': 0, 'reused_clean_and_replay_pools': 4, 'gpu_jobs_launched': 0}), flush=True)
