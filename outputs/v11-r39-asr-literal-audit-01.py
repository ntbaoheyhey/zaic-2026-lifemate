"""Offline literal-overlap diagnostic; never imported by inference."""
import argparse
import json
from pathlib import Path

from lifemate.asr import normalized_text
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp
from r11_rationalize import digest
from render_fewshot_training import verify_paths


def scalars(value, path=()):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from scalars(child, (*path, str(key)))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from scalars(child, (*path, str(index)))
    elif isinstance(value, (str, int, float)) and not isinstance(value, bool):
        text = normalized_text(str(value)).strip()
        if text:
            yield '.'.join(path), text


def contains(text, value):
    return f' {value} ' in f' {normalized_text(text).strip()} '


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--pairs', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert not args.output.exists() and not args.output.is_absolute()
    plan_path = Path('outputs/v11-r6-asr-pair-train16-plan-02.json')
    plan = json.loads(plan_path.read_text())
    verify_paths(plan['input_sha256'])
    raw_path = Path('data/train/train.jsonl')
    raw = {row['id']: row for row in read_jsonl(raw_path)}
    pairs = {r['id']: r for r in read_jsonl(args.pairs)} if args.pairs else {}
    if args.pairs:
        assert set(pairs) == set(plan['ids']) and len(pairs) == 16
    rows = []
    for sid in plan['ids']:
        source = raw[sid]
        all_literals, anchored = [], []
        for index, call in enumerate(source['label']['tool_calls']):
            for path, text in scalars(call['arguments']):
                entry = {'call_index': index, 'tool': call['name'], 'field': path, 'literal': text}
                all_literals.append(entry)
                if contains(source['audio_text'], text):
                    anchored.append(entry)
        row = {'id': sid, 'all_argument_scalars': len(all_literals), 'reference_anchored': len(anchored)}
        if args.pairs:
            pair = pairs[sid]
            assert pair['audio'] == source['audio']
            for entry in anchored:
                entry['primary_present'] = contains(pair['primary'], entry['literal'])
                entry['alternative_present'] = bool(pair['alternatives']) and contains(pair['raw_alternative'], entry['literal'])
            row.update(
                primary_present=sum(e['primary_present'] for e in anchored),
                newly_available_in_alternative=sum(not e['primary_present'] and e['alternative_present'] for e in anchored),
                primary_only=sum(e['primary_present'] and not e['alternative_present'] for e in anchored),
            )
        row['literal_details'] = anchored
        rows.append(row)
    inputs = [plan_path, raw_path, Path(__file__)] + ([args.pairs] if args.pairs else [])
    total_keys = ['all_argument_scalars', 'reference_anchored']
    if args.pairs:
        total_keys += ['primary_present', 'newly_available_in_alternative', 'primary_only']
    report = {
        'time': timestamp(), 'status': 'complete' if args.pairs else 'inventory-prepared',
        'samples': len(rows), 'totals': {k: sum(r[k] for r in rows) for k in total_keys},
        'rows_with_anchored_literals': sum(bool(r['reference_anchored']) for r in rows),
        'rows': rows, 'input_sha256': {str(p): digest(p) for p in inputs},
        'scope': 'Offline current-utterance literal overlap only. Repeated gold argument instances counted separately; no semantic match, number normalization, inferred IDs, or causality claim. Missing overlap does not imply unavailable semantic evidence. No inference selection or R6 gate change.',
    }
    atomic_json(args.output, report)
    print(json.dumps({k: report[k] for k in ['status', 'samples', 'totals', 'rows_with_anchored_literals']}))


if __name__ == '__main__':
    main()
