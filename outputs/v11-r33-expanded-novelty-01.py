import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from r11_rationalize import digest
from render_fewshot_training import verify_paths
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp

out = Path('outputs/v11-r33-expanded-novelty-01.json')
assert not out.exists()
sources = ['outputs/v11-r5-render-main-e5-01', 'outputs/v11-r5-render-r4-grounded-e5-02', 'outputs/v11-r3-expanded-render-e5-02']
reports, rows, inputs = [], [], []
for directory in sources:
    directory = Path(directory)
    report = json.loads((directory / 'report.json').read_text())
    verify_paths(report['files_sha256'])
    reports.append(report)
    rows.append(read_jsonl(directory / 'train-ready.jsonl'))
    inputs += [directory / 'report.json', directory / 'train-ready.jsonl']
for key in ['retrieval', 'bank', 'max_seq_length', 'training_empty_source_fraction']:
    assert len({json.dumps(r[key], sort_keys=True) for r in reports}) == 1
base = rows[0] + rows[1]
expanded = rows[2]
prompts = defaultdict(list)
for row in base:
    prompts[row['prompt']].append(row)
prior = {(r['prompt'], r['completion']) for r in base}
base_sources = {r['source_id'] for r in base}
all_prompts = defaultdict(list)
for row in base + expanded:
    all_prompts[row['prompt']].append(row)
categories = Counter()
by_category_terminal = Counter()
details = []
groups = defaultdict(list)
for row in expanded:
    category = 'exact_prior_pair' if (row['prompt'], row['completion']) in prior else 'alternative_target_known_prompt' if row['prompt'] in prompts else 'new_prompt'
    tools = re.findall(r'<function=([^>]+)>', row['completion'])
    fields = re.findall(r'<parameter=([^>]+)>', row['completion'])
    assert len(tools) == (0 if row['terminal'] else 1)
    detail = {'id': row['id'], 'source_id': row['source_id'], 'trajectory_id': row['trajectory_id'],
              'category': category, 'terminal': row['terminal'], 'tools': tools, 'fields': fields,
              'completion_tokens': row['completion_tokens'], 'new_source': row['source_id'] not in base_sources}
    details.append(detail)
    groups[row['trajectory_id']].append(detail)
    categories[category] += 1
    by_category_terminal[f'{category}|terminal={row["terminal"]}'] += 1
novel_calls = [r for r in details if r['category'] != 'exact_prior_pair' and not r['terminal']]
conflicts = [{'ids': [r['id'] for r in group], 'source_ids': sorted({r['source_id'] for r in group})}
             for group in all_prompts.values() if len({r['terminal'] for r in group}) > 1]
new_prompt_calls = [r for r in novel_calls if r['category'] == 'new_prompt']
result = {'time': timestamp(), 'pairs': len(expanded), 'trajectories': len(groups),
          'categories': dict(categories), 'category_terminal': dict(by_category_terminal),
          'all_pairs_prior_trajectories': sum(all(r['category'] == 'exact_prior_pair' for r in group) for group in groups.values()),
          'sources': len({r['source_id'] for r in details}),
          'new_sources': sorted({r['source_id'] for r in details if r['new_source']}),
          'novel_call_pairs': len(novel_calls),
          'novel_call_sources': len({r['source_id'] for r in novel_calls}),
          'novel_call_tools': dict(Counter(t for r in novel_calls for t in r['tools'])),
          'new_prompt_call_tools': dict(Counter(t for r in new_prompt_calls for t in r['tools'])),
          'novel_call_target_tokens': sum(r['completion_tokens'] for r in novel_calls),
          'terminal_continuation_conflicts': conflicts,
          'internal_duplicate_pairs': len(expanded) - len({(r['prompt'], r['completion']) for r in expanded}),
          'details': details,
          'input_sha256': {str(p): digest(p) for p in [*inputs, Path('outputs/v11-r33-expanded-novelty-plan-01.json')]},
          'code_sha256': digest(__file__),
          'scope': 'Exact text novelty, not semantic novelty, model gain, or isolated STaR evidence. Existing short pilot, seed, prompts and checkpoints unchanged. No new training dataset created.'}
atomic_json(out, result)
print(json.dumps({k: v for k, v in result.items() if k not in ['details', 'input_sha256', 'novel_call_tools', 'new_prompt_call_tools', 'new_sources']}))
