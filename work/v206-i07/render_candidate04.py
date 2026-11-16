"""Render only changed accepted G3 rows; preserve all earlier outputs."""
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from transformers import AutoTokenizer
from v20_train_core import render_trajectory
from lifemate.run_io import atomic_json

root = Path('outputs/handoff/v20/g3-candidate-04')
old = Path('outputs/handoff/v20/g3-candidate-03')
assert not (root / 'report.json').exists()

def load_rows(directory):
    manifest = json.loads((directory / 'manifest.json').read_text())
    content = (directory / 'messages.jsonl').read_bytes()
    assert hashlib.sha256(content).hexdigest() == manifest['messages_sha256']
    rows = [json.loads(line) for line in content.splitlines()]
    assert len(rows) == len({row['id'] for row in rows}) == manifest['sources']
    return rows, manifest

rows, manifest = load_rows(root)
previous, _ = load_rows(old)
previous = {row['id']: row for row in previous}
old_report = json.loads((old / 'report.json').read_text())
assert old_report['render_pass']
report = {'sources': len(rows), 'templates': {}, 'g3_frozen': False,
          'launch_authorized': False, 'masking_fraction': manifest['masked_fraction']}
for arm, path in [('G0-A', 'models/hf-qwen3.5-4b'),
                  ('G0-B', 'outputs/handoff/v20/qwen3-tokenizer')]:
    tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
    template_sha = hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
    assert template_sha == old_report['templates'][arm]['chat_template_sha256']
    lengths_path = old / (arm + '-lengths.jsonl')
    cached = {r['id']: r for r in map(json.loads, lengths_path.read_text().splitlines())}
    assert set(cached) == set(previous)
    tokens = supervised = maximum = reused = changed = 0
    failures = []
    started = time.monotonic()
    with (root / (arm + '-lengths.jsonl')).open('x') as stream:
        for row in rows:
            try:
                prior = previous.get(row['id'])
                if prior is not None and all(prior[k] == row[k] for k in ('messages', 'tools')):
                    record = cached[row['id']]
                    reused += 1
                else:
                    rendered = render_trajectory(row['messages'], row['tools'], tokenizer)
                    record = {'id': row['id'], 'tokens': len(rendered['input_ids']),
                              'supervised': sum(t != -100 for t in rendered['labels'])}
                    changed += 1
                stream.write(json.dumps(record) + '\n')
                tokens += record['tokens']
                supervised += record['supervised']
                maximum = max(maximum, record['tokens'])
            except ValueError as error:
                failures.append({'id': row['id'], 'error': str(error)})
    report['templates'][arm] = {
        'rendered': reused + changed, 'tokens': tokens, 'max_tokens': maximum,
        'supervised_tokens': supervised, 'reused_identical_rows': reused,
        'new_or_changed_rows_rendered': changed, 'failures': failures,
        'render_seconds': time.monotonic() - started, 'chat_template_sha256': template_sha,
        'cached_lengths_sha256': hashlib.sha256(lengths_path.read_bytes()).hexdigest(),
        'minimum_tokens_per_second_2epochs_11h': 2 * tokens / (11 * 3600),
        'minimum_tokens_per_second_3epochs_11h': 3 * tokens / (11 * 3600)}
    atomic_json(root / 'render-progress.json', report)
    print(json.dumps({'arm': arm, 'rendered': reused + changed, 'reused': reused,
                      'changed': changed, 'tokens': tokens, 'failures': len(failures)}), flush=True)
report['render_pass'] = all(t['rendered'] == len(rows) and not t['failures']
                            for t in report['templates'].values())
report['projection_note'] = 'Necessary amortized rates exclude evaluation/setup; G1 pass still required.'
atomic_json(root / 'report.json', report)
