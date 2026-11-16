"""Render W-PM cross-fit noisy views when READY, without waiting or touching gold."""
import copy
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from v22_data import digest, noisy_view, transcripts_for, validate_sources
from v20_train_core import render_trajectory
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json

repo = Path.cwd()
bus = repo / 'outputs/handoff/v22'
old = json.loads((bus / 'datasets.json').read_text())
crossfit = json.loads((bus / 'B2A.json').read_text()).get('crossfit_transcripts_wpm', {})
if crossfit.get('status') != 'READY':
    print(json.dumps({'status': 'NOT_READY', 'launches_must_not_wait': True}))
    raise SystemExit(0)
assert crossfit['source_disjoint'] and crossfit['clips'] == 5036
transcripts, provenance = transcripts_for(repo)
assert provenance['name'] == 'W-PM-crossfit'
assert provenance['clips'] == crossfit['clips']
assert list(provenance['files'].values()) == [crossfit['transcripts_sha256']]
if old['asr'] == provenance:
    print(json.dumps({'status': 'ALREADY_READY', 'source': provenance['name']}))
    raise SystemExit(0)
raw = {r['id']: r for r in read_jsonl(Path.home() / 'Downloads/train+public_test/train/train.jsonl')}
expected_audio = {t['audio'] for row in raw.values() for t in [row] + [t for t in row.get('history', []) if t.get('role') == 'user']}
assert set(transcripts) == expected_audio and len(expected_audio) == 5036
gold_path = repo / old['pools']['GOLD_ALL']['messages']
assert digest(gold_path.read_bytes()) == old['pools']['GOLD_ALL']['messages_sha256']
gold = [r for r in read_jsonl(gold_path) if r['kind'] == 'gold']
assert len(gold) == len(raw) == 1545 and {r['id'] for r in gold} == set(raw)
noisy, dropped = [], []
for row in gold:
    view = noisy_view(row, raw[row['id']], transcripts, provenance['name'])
    if view is None:
        dropped.append(row['id'])
        continue
    assert view['tools'] == row['tools']
    assert [m for m in view['messages'] if m['role'] != 'user'] == [m for m in row['messages'] if m['role'] != 'user']
    noisy.append(view)
excluded = set(old['excluded_ancestry'])
pools = {'NOISY_DEV': [r for r in noisy if r['parent_id'] not in excluded], 'NOISY_ALL': noisy}
from transformers import AutoTokenizer
tokenizer = AutoTokenizer.from_pretrained(bus.parent / 'v20/qwen3-tokenizer', local_files_only=True)
assert digest(tokenizer.chat_template.encode()) == old['template_sha256']
output = bus / ('datasets-wpm-' + crossfit['transcripts_sha256'][:12])
output.mkdir(exist_ok=True)
report = copy.deepcopy(old)
report['asr'] = provenance
report['wpm_refresh'] = {
    'time': datetime.now().astimezone().isoformat(), 'source_job': crossfit['job'],
    'transcripts_sha256': crossfit['transcripts_sha256'], 'source_disjoint': True,
    'scope': 'Unstarted noisy arms and Sunday wave two only; Friday exact resumes keep original pools',
    'changed_pools': list(pools), 'reused_pools': ['GOLD_DEV', 'GOLD_ALL', 'REPLAY_PUBLIC', 'REPLAY_MASKED'],
    'drop_rule': 'Any empty spoken-turn transcript; no other row filtering',
    'dropped_empty_sources': dropped, 'transcript_empty_count': sum(not t.strip() for t in transcripts.values()),
    'assistant_targets_and_observations_unchanged': True,
}
for name, rows in pools.items():
    validate_sources(rows, excluded, final_all_data=name.endswith('_ALL'))
    folder = output / name
    folder.mkdir(exist_ok=True)
    messages, training = folder / 'messages.jsonl', folder / 'training.jsonl'
    messages.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
    maximum = 0
    with training.open('w') as stream:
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
    print(json.dumps({'pool': name, 'rows': len(rows), 'max_tokens': maximum}), flush=True)
for name in report['wpm_refresh']['reused_pools']:
    assert report['pools'][name] == old['pools'][name]
    for field in ('messages', 'training'):
        assert digest((repo / old['pools'][name][field]).read_bytes()) == old['pools'][name][field + '_sha256']
atomic_json(output / 'datasets.json', report)
atomic_json(output / 'previous-datasets.json', old)
atomic_json(bus / 'datasets.json', report)
print(json.dumps({'status': 'W_PM_NOISY_POOLS_READY', 'dropped_empty_sources': len(dropped), 'test_rows': 0}), flush=True)
