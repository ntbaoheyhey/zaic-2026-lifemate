"""Assemble and record two measured A3 shards without score gates."""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['.worktrees/train/scripts', '.worktrees/train/src']
from autopilot_state import locked
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json
from v22_public import assemble
from v22_results import append_results
from v22_training import sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest_key')
    parser.add_argument('--root', type=Path, default=Path.home() / 'Downloads/train+public_test')
    args = parser.parse_args()
    bus = Path('outputs/handoff/v22')
    manifest_path = bus / 'v24A-public-inputs.json'
    manifest = json.loads(manifest_path.read_text())
    manifest_key = args.manifest_key
    arm = manifest['arms'][manifest_key]
    args.arm = arm['arm']
    schedule = json.loads((bus / 'v24A-public-plan.json').read_text())
    assert args.arm in ({r['arm'] for r in schedule['jobs']} | {'soup-F4-F4s'}
                        | set(schedule.get('soups', {})))
    rows = sorted(arm['shards'], key=lambda row: row['index'])
    assert [row['index'] for row in rows] == [0, 1]
    shards, predictions, traces = [], [], []
    for row in rows:
        folder = Path('outputs/kaggle') / row['job'] / 'collected'
        receipt = json.loads((folder / 'collection.json').read_text())
        assert receipt['job'] == row['job'] and receipt['weights_downloaded'] is False
        subdir = row.get('collection_subdir', '')
        evidence_root = folder
        folder = folder / subdir
        assert folder.resolve().is_relative_to(evidence_root.resolve())
        for filename in ('public.jsonl', 'public.traces.jsonl', 'public.run.json'):
            relative = (Path(subdir) / filename).as_posix()
            assert receipt['files_sha256'][relative] == sha(folder / filename)
        shards.append(folder)
        predictions.extend(read_jsonl(folder / 'public.jsonl'))
        traces.extend(read_jsonl(folder / 'public.traces.jsonl'))
    assert len(predictions) == len(traces) == 634
    selected = arm['asr_selected_record']
    epoch = selected['epoch']
    assert selected['name'] in {'W-PM', 'W-PL'}
    assert arm['phase'] == 'final'
    asr_tag = selected['name'].lower().replace('-', '')
    checkpoint_key=arm['checkpoint']+('-'+arm['soup_parent']['checkpoint'] if arm.get('soup_parent') else '')
    output = Path('outputs/public') / f'v24-{args.arm.lower()}-{checkpoint_key}-{arm["phase"]}-alpha1-{asr_tag}-e{epoch}-{selected["sha256"][:8]}-public.jsonl'
    if output.exists():
        validation = json.loads(output.with_suffix('.validation.json').read_text())
        assert validation['sha256'] == sha(output)
        assert validation['source_evidence'] == [
            {'predictions_sha256': sha(folder / 'public.jsonl'),
             'traces_sha256': sha(folder / 'public.traces.jsonl')} for folder in shards
        ]
    else:
        validation = assemble(args.root, shards, output)
    assert validation['status'] == 'READY_FOR_USER_UPLOAD'
    assert validation['kit_validation_exit'] == 0 and validation['samples'] == 634
    assert validation['asr'] == selected['name']
    empty = sum(not row['tool_calls'] for row in predictions)
    asks = sum(bool(row['tool_calls']) and row['tool_calls'][-1]['name'] == 'sys.ask_missing_info'
               for row in predictions)
    timeouts = sum(bool(row['timed_out']) for row in traces)
    over30 = sum(bool(row['timed_out']) or row['elapsed_seconds'] is None
                 or row['elapsed_seconds'] > 30 for row in traces)
    assert empty == validation['empty'] and timeouts == validation['timeouts']
    checkpoint = arm['checkpoint']
    source = Path('outputs/kaggle') / arm['source_job'] / 'collected'
    training = json.loads((source / 'fit/checkpoints' / checkpoint / 'training.json').read_text())
    seen = training['state']['sources_seen']
    assert int(checkpoint.removeprefix('c')) == seen
    checkpoint_label=f'{args.arm}-c{seen}'
    sources_seen=seen
    if arm.get('soup_parent'):
        parent=arm['soup_parent']
        second=json.loads((Path('outputs/kaggle')/parent['job']/'collected/fit/checkpoints'/parent['checkpoint']/'training.json').read_text())
        second_seen=second['state']['sources_seen']
        assert int(parent['checkpoint'][1:])==second_seen
        assert parent['selection_rule'].startswith('Exact final checkpoint')
        first_arm = arm['selection']['arm']
        second_arm = parent['arm']
        checkpoint_label=f'soup({first_arm}-c{seen},{second_arm}-c{second_seen})'
        sources_seen={first_arm:seen,second_arm:second_seen}
    stamp = datetime.now().astimezone().isoformat()
    record = {
        'session': 'A', 'time': stamp, 'checkpoint': checkpoint_label,
        'arm': args.arm, 'sources_seen': sources_seen, 'metric': 'public_file_validated',
        'value': True, 'timeouts': timeouts, 'empty': empty,
        'ask_missing_info_last': asks, 'asr': selected['name'], 'asr_epoch': epoch,
        'asr_sha256': selected['files_sha256']['model.safetensors'],
        'watchdog': 50, 'job': '+'.join(dict.fromkeys(row['job'] for row in rows)),
        'samples': 634, 'file': str(output), 'sha256': sha(output),
        'kit_validation_exit': 0, 'batch_all_sample_clips': True,
        'public_score': None,
        'at_30': {'watchdog': 30, 'timeouts_or_over_budget': over30,
                  'public_score': None, 'method': 'Trace duration diagnostic; no public labels'},
    }
    diffs = json.loads((bus / 'C2A.json').read_text()).get('public_diffs', [])
    comparison = next((d for d in diffs if d.get('sha256') == record['sha256']), None)
    record['C_diff_vs_BEST'] = comparison
    record['memory_fix_commit'] = arm['memory_fix_commit']
    diff_text = str(comparison['identical_pct']) + '% identical' if comparison else 'pending'
    added = append_results(bus / 'RESULTS.jsonl', [record])
    public = bus / 'PUBLIC.md'
    with locked(public):
        previous = public.read_text()
        if f'| {output} |' not in previous:
            text = f'\n## A {args.arm} {arm["phase"]} v24 public handoff {stamp}\n\n'
            text += f'Official kit validation passed for all634 samples. Measure the exact collected final checkpoint with the recorded {selected["name"]} export. Empty reference53; last ask_missing_info reference60. The 30-second count is a trace diagnostic, not a public score.\n\n'
            text += '| File | Checkpoint | ASR | Empty | Last ask_missing_info | Timeouts@50 | Over budget@30 | SHA256 | Public | C diff vs BEST |\n'
            text += '|---|---|---|---:|---:|---:|---:|---|---|---|\n'
            text += f'| {output} | {checkpoint_label} alpha1 | {selected["name"]} epoch{epoch} | {empty} | {asks} | {timeouts} | {over30} | {record["sha256"]} | awaiting user score | {diff_text} |\n'
            public.write_text(previous + text)
    atomic_json(output.with_suffix('.handoff.json'), record)
    with locked(manifest_path):
        current = json.loads(manifest_path.read_text())
        current['arms'][manifest_key].update(status='READY_FOR_USER_UPLOAD', public_file=str(output),
                                        public_sha256=record['sha256'], empty=empty,
                                        ask_missing_info_last=asks, timeouts=timeouts,
                                        recorded_at=stamp)
        atomic_json(manifest_path, current)
    print(json.dumps({'file': str(output), 'empty': empty, 'ask_missing_info_last': asks,
                      'timeouts': timeouts, 'over_budget_at30': over30, 'results_added': added}))


if __name__ == '__main__':
    main()
