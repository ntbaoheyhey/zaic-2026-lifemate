"""Collect complete paired transcripts and score with C's unchanged local metric."""
import json
import sys
from pathlib import Path
from kaggle_common import BUS, authenticate, atomic_json, edit_claims, load, locked, now, sha
from v22_results import append_results
from v24_asr_beam import pilot_verdict

job = 'v24b-wpl-beam534-01'
report_path = BUS / (job + '-result.json')
if report_path.exists():
    print(json.dumps({'job': job, 'verdict': load(report_path)['verdict'], 'already_collected': True})); sys.exit()
claim = next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == job)
assert claim['session'] == 'V24B'
plan = load(Path('kaggle/jobs') / job / 'cpu-preflight.json')
out = Path('outputs/kaggle') / job / 'collected'; receipt_path = out / 'collection.json'
if not receipt_path.exists():
    api, _ = authenticate(claim['account'])
    status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    with edit_claims(handoff=str(BUS / 'B-NOW.md')) as document:
        entry = next(c for c in document['claims'] if c['job'] == job)
        entry.update(last_verified_at=now().isoformat(), last_remote_status=status)
    if status not in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}:
        print(json.dumps({'job': job, 'status': status})); sys.exit()
    privacy = load(out.parent / 'launch/privacy.json')
    assert privacy['private'] and privacy['group_editor_verified']
    out.mkdir(parents=True, exist_ok=True)
    cursor, seen = None, set()
    while True:
        files, cursor = api.kernels_output(claim['kernel_slug'] + '/1', str(out),
            file_pattern=r'^(metrics|provenance)[.]json$|^install[.]log$|^beam/[^/]+[.]jsonl?$',
            quiet=True, force=False, page_size=100, page_token=cursor)
        if not cursor: break
        assert cursor not in seen; seen.add(cursor)
    q = api.quota_view().gpu_quota
    assert q.time_reserved.total_seconds() == 0
    remaining = (q.total_time_allowed - q.time_used).total_seconds() / 3600
    actual = claim['quota_at_claim'] - remaining
    receipt = {'job': job, 'time': now().isoformat(), 'remote_status': status,
        'gpu_hours_actual': actual, 'physical_gpu_hours_actual': 2 * actual,
        'physical_cap_pass': 2 * actual <= 1, 'quota_remaining_after': remaining,
        'weights_downloaded': False,
        'files_sha256': {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}}
    atomic_json(receipt_path, receipt)
    with edit_claims(handoff=str(BUS / 'B-NOW.md')) as document:
        entry = next(c for c in document['claims'] if c['job'] == job)
        entry.update(status='done' if status == 'COMPLETE' else 'failed', collected_at=receipt['time'],
                     gpu_hours_actual=actual, physical_gpu_hours_actual=2 * actual,
                     quota_remaining_after=remaining)
receipt = load(receipt_path)
assert receipt['remote_status'] == 'COMPLETE', 'Retain failure evidence and diagnose; never score partial arms'
assert receipt['physical_cap_pass'], 'The pilot exceeded the registered physical budget'
provenance = load(out / 'provenance.json')
assert provenance['source_sha256'] == plan['source_sha256']
assert provenance['model_sha256'] == plan['model_sha256'] and provenance['heldout'] is True
assert provenance['optimization_steps'] == 0 and provenance['labels_used_for_decoding'] is False
runtime = load(out / 'metrics.json'); assert runtime['status'] == 'complete'
sys.path.insert(0, '../c-asr/scripts')
from c_analyze_gold import analyze
from c_asr_common import lexicons, read_jsonl
data = Path.home() / 'Downloads/train+public_test'
dev = read_jsonl(BUS / 'asr-data/asr_dev.jsonl'); assert sha(BUS / 'asr-data/asr_dev.jsonl') == plan['dev_sha256']
train_rows = read_jsonl(data / 'train/train.jsonl')
train = {r['id']: r for r in train_rows}
lex = lexicons(train_rows, [data / 'train/train_tools_catalog.json', data / 'public_test/public_test_tools_catalog.json'])
metrics = {}
for arm in ['greedy', 'beam5']:
    p = out / 'beam' / (arm + '-transcripts.jsonl'); rows = read_jsonl(p)
    assert len(rows) == 534 and len({r['clip'] for r in rows}) == 534
    expected = {(r['clip'], r['source_id'], r['turn']) for r in dev}
    assert {(r['clip'], r['source_id'], r['turn']) for r in rows} == expected
    assert sha(p) == runtime['arms'][arm]['transcripts_sha256']
    metrics[arm], _ = analyze(dev, {r['clip']: r['text'] for r in rows}, train, lex, arm)
    assert metrics[arm]['empty'] == runtime['arms'][arm]['empty']
verdict = pilot_verdict(metrics['greedy'], metrics['beam5'])
report = {'job': job, 'time': receipt['time'], 'metrics': metrics, 'runtime': runtime,
          'verdict': verdict, 'collection': str(receipt_path),
          'scorer_sha256': {n: sha(Path('../c-asr/scripts') / n) for n in ['c_analyze_gold.py', 'c_asr_common.py']},
          'public_file_authorized': verdict['value'] == 'pass',
          'latency_note': 'ASR_DEV paired timings are measured. Full-public end-to-end beam timing is not measured; no timing pass is inferred.'}
atomic_json(report_path, report)
rows = []
for arm in ['greedy', 'beam5']:
    m = metrics[arm]
    rows.append({'session': 'B', 'time': receipt['time'], 'model': 'W-PL', 'checkpoint': 'heldout-e4-' + arm,
        'metric': 'ASR_DEV_CER', 'value': m['cer'], 'job': job, 'heldout': True,
        'clips': m['clips'], 'empty': m['empty'], 'broken_arguments': m['broken_arguments'],
        'eligible_arguments': m['eligible_arguments'],
        'T4_seconds_per_clip': runtime['arms'][arm]['seconds_per_clip']})
rows.append({'session': 'B', 'time': receipt['time'], 'model': 'W-PL', 'checkpoint': 'heldout-e4-beam5',
             'metric': 'pilot_verdict', 'value': verdict['value'], 'job': job,
             'checks': verdict, 'evidence': str(report_path)})
append_results(BUS / 'RESULTS.jsonl', rows)
with locked(BUS / 'B2A.json'):
    p = BUS / 'B2A.json'; d = load(p); d['beam_pilot'].update(status=verdict['value'].upper(), report=str(report_path),
        verdict=verdict, public_file_authorized=report['public_file_authorized']); atomic_json(p, d)
print(json.dumps({'job': job, 'verdict': verdict, 'quality': {a: {k: m[k] for k in ['cer', 'empty', 'broken_arguments', 'eligible_arguments']} for a, m in metrics.items()},
                  'T4_seconds_per_clip': {a: runtime['arms'][a]['seconds_per_clip'] for a in metrics}}))
