"""Check and render C's measured hard-example pack for a possible W2b arm."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['.worktrees/train/scripts', '.worktrees/train/src']
from v23_synth_intake import check_text_duplicates, text_key, call_only_render, row_contract
from v24_mining_prepare import file_sha
from lifemate.data import tools_from_catalog
from lifemate.prompt_render import render_chat
from lifemate.run_io import atomic_json
from transformers import AutoTokenizer

repo = Path.cwd()
bus = repo / 'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
c = load(bus / 'C2A.json')
entry = c['hard_examples']
data = load(bus / 'datasets.json')
a = load(bus / 'A2C.json')['hard_example_run']
assert entry['leak_check'] == 'pass' and file_sha(entry['path']) == entry['sha256']
assert entry['outcomes_sha256'] == a['sha256'] == file_sha(a['path'])
assert entry['manifest_sha256'] == a['manifest_sha256'] == file_sha(a['manifest'])
audit = load(entry['manual_audit'])
assert file_sha(entry['manual_audit']) == entry['manual_audit_sha256']
assert audit['pack_sha256'] == entry['sha256'] and audit['status'] == 'pass'
assert len(audit['audit']) == 20
passed = sum(r['verdict'] == 'pass' for r in audit['audit'])
assert passed >= 18
leak = load(entry['leak_receipt'])
assert leak['leak_check'] == 'pass'
assert any(r['path'] == entry['path'] and r['sha256'] == entry['sha256']
           and r['public_ids'] == r['exclusive_sixgrams'] == r['listening_note_violations'] == 0
           for r in leak['files'])
hold = load(entry['holdout_check'])
assert hold['status'] == 'pass' and hold['pack_sha256'] == entry['sha256']
assert hold['holdout_overlap'] == hold['excluded_overlap'] == 0
rows = [json.loads(l) for l in Path(entry['path']).read_text().splitlines()]
selected = {r['id']: r for r in rows}
assert len(selected) == len(rows) == entry['rows']
failures = {r['id'] for r in map(json.loads, Path(a['path']).read_text().splitlines()) if r['passed'] is False}
assert set(selected) <= failures
assert all(not r[k].startswith(('public_', 'private_')) for r in rows for k in ['id', 'parent_id'])
ex = set(c.get('synth_quality_exclusions', {}).get('row_ids', []))
assert not any(r['id'] in ex or r['parent_id'] in ex for r in rows)
reference = set()
for name in ['GOLD_ALL', 'REPLAY_PUBLIC', 'REPLAY_MASKED']:
    p = data['pools'][name]
    assert file_sha(p['messages']) == p['messages_sha256']
    reference.update(text_key(json.loads(l)) for l in Path(p['messages']).read_text().splitlines())
check_text_duplicates(rows, reference)
found, hold_ids, hold_texts = set(), set(), set()
source_pins = []
for batch in data['synth_batches']:
    for key in ['messages', 'hold']:
        assert file_sha(batch[key]) == batch['files_sha256'][Path(batch[key]).name]
    for line in Path(batch['hold']).read_text().splitlines():
        r = json.loads(line)
        hold_ids.update([r['id'], r.get('parent_id', r['id'])])
        hold_texts.add(text_key(r))
    count = 0
    with Path(batch['messages']).open() as stream:
        for line in stream:
            r = json.loads(line)
            if r['id'] in selected:
                assert r == selected[r['id']] and r['id'] not in found
                found.add(r['id'])
                count += 1
    if count:
        source_pins.append({'batch': batch['batch'], 'messages_sha256': batch['files_sha256']['messages.jsonl'], 'rows': count})
assert found == set(selected)
assert not any(r['id'] in hold_ids or r['parent_id'] in hold_ids or text_key(r) in hold_texts for r in rows)
root = Path.home() / 'Downloads/train+public_test'
catalog = tools_from_catalog(root, 'train')
for name, spec in tools_from_catalog(root, 'public_test').items():
    assert name not in catalog or catalog[name] == spec
    catalog[name] = spec
tok = AutoTokenizer.from_pretrained(repo / 'work/v2010-tool-transfer', local_files_only=True)
assert hashlib.sha256(tok.chat_template.encode()).hexdigest() == data['template_sha256']
out = repo / 'work/v24a/hard-intake' / entry['sha256'][:16]
assert not out.exists()
out.mkdir(parents=True)
kept, previews, dropped = [], [], []
with (out / 'training.jsonl').open('w') as stream:
    for r in rows:
        row_contract(r, catalog)
        text = render_chat(tok, r['messages'], tools=r['tools'], add_generation_prompt=False)
        count = len(tok.encode(text, add_special_tokens=False))
        if count > 16384:
            dropped.append({'id': r['id'], 'tokens': count})
            continue
        render = call_only_render(r, tok, 16384)
        payload = {k: r[k] for k in ['id', 'parent_id', 'kind', 'function_masked']}
        payload.update({k: render[k] for k in ['input_ids', 'labels', 'spans', 'masked_history_message_indices']})
        assert any(x != -100 for x in payload['labels'])
        stream.write(json.dumps(payload, ensure_ascii=False) + '\n')
        kept.append(r)
        if len(previews) < 5:
            previews.append({'id': r['id'], 'tokens': count, 'rendered': render['text'], 'spans': render['spans'], 'masked_history_message_indices': render['masked_history_message_indices']})
for name, items in [('messages.jsonl', kept), ('rendered-5.jsonl', previews)]:
    (out / name).write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in items))
report = {'status': 'RENDER_REVIEW_PENDING', 'time': datetime.now().astimezone().isoformat(),
          'input': entry, 'input_sha256': entry['sha256'], 'rows': len(kept), 'source_rows': len(rows),
          'original_labels_unchanged': True, 'only_measured_failures': True, 'manual_audit': str(passed) + '/20',
          'source_batch_pins': source_pins, 'overlength_dropped': dropped, 'test_source_count': 0,
          'train_replay_text_duplicates': 0, 'holdout_overlap': 0, 'excluded_overlap': 0,
          'rendered_examples': len(previews), 'template_sha256': data['template_sha256'], 'tool_cards': None,
          'files_sha256': {name: file_sha(out / name) for name in ['messages.jsonl', 'training.jsonl', 'rendered-5.jsonl']},
          'use': 'W2b only if selected; preserve all running and W2a data pins'}
atomic_json(out / 'report.json', report)
print(json.dumps({k: report[k] for k in ['status', 'rows', 'manual_audit', 'overlength_dropped', 'rendered_examples']}))
print(str(out.relative_to(repo)))
