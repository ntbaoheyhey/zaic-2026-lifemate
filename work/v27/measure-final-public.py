"""Produce and independently check completed G1 public files under v27.7/P."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
croot = Path.home() / '.codex/worktrees/c-asr/zaic'
sys.path[:0] = [str(root / p) for p in ('scripts', 'src', '.worktrees/v26d/scripts')]
sys.path += [str(croot / 'scripts'), str(croot / 'work/c-rehearsal')]
from lifemate.run_io import atomic_json
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from v22_public import assemble
from v26a_public_results import public_evidence
from v26a_measure import OVERLAYS
from v26a_score import score
from v26_results import checked_collection as checked_parent, controller_review
from v20_score_g0 import collect_panel, rollout_metric
from v22_measurement import at_budget
from v26_counters import read_rows, reference_predictions, summarize, markdown_row
from refresh_public_diffs import scored_inventory

bus = root / 'outputs/handoff/v22'
data = Path.home() / 'Downloads/train+public_test'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()

def all_scored():
    files = [{'file': str(p.relative_to(root)), 'sha256': sha(p)}
             for p in sorted((root / 'outputs/public').rglob('*.jsonl'))]
    scores, evidence = scored_inventory(load(bus / 'C2A.json'), files, (bus / 'PUBLIC.md').read_text(),
        [root / 'outputs/handoff/v20/RESULTS.jsonl', bus / 'RESULTS.jsonl'])
    for path in (root / 'outputs/public').rglob('*.score.json'):
        row = load(path)
        if type(row.get('public_score')) not in (int, float):
            continue
        file = root / row['file']
        assert file.exists() and sha(file) == row['sha256']
        scores.add(row['sha256'])
        evidence[row['sha256']] = str(path.relative_to(root))
    by_sha = {item['sha256']: item for item in files}
    assert scores <= by_sha.keys(), 'A scored file is unavailable; identity gate cannot pass'
    assert len(scores) >= 9
    return [{**by_sha[pin], 'score_evidence': evidence[pin]} for pin in sorted(scores)]

def raw_a152(job, public_job, dest):
    directory = root / 'outputs/kaggle' / job
    if not (directory / 'collected/collection.json').exists():
        return {'status': 'PENDING', 'job': job, 'delta': None}
    plan = load(directory / 'launch/plan.local.json')
    assert plan['g1_matched_public']['job'] == public_job
    assert plan['g1_matched_public']['plan_sha256'] == sha(root / 'outputs/kaggle' / public_job / 'launch/plan.local.json')
    parent_job = plan['g1_matched_parent_job']
    parent_dir = root / 'outputs/kaggle' / parent_job
    _, pre, _ = checked_parent(root, parent_job)
    spec = pre['checkpoint_spec']
    evaluation = root / 'work/v27/checker/evaluation'
    assert sha(evaluation / 'manifest.json') == spec['evaluation_manifest_sha256']
    ids = load(evaluation / 'manifest.json')['panels']['A152']
    panel = collect_panel([parent_dir / f'collected/p{i}/A152.jsonl' for i in (0, 1)], ids)
    assert panel['complete']
    metric = rollout_metric(panel, ids, data, {r['id']: r for r in read_jsonl(data / 'train/train.jsonl')},
        tools_from_catalog(data, 'train'), load_runtime(data, 'train'))
    parent = {'job': parent_job, 'spec': spec, 'at_50': at_budget(metric, 50),
        'source_overlay_sha256': pre['source_overlay_sha256'],
        'collection_sha256': sha(parent_dir / 'collected/collection.json')}
    parent['score'] = parent['at_50']['value']
    parent_path, child_path = dest / 'parent-raw-score.json', dest / 'child-raw-score.json'
    assert not parent_path.exists() and not child_path.exists()
    atomic_json(parent_path, parent)
    score(root, job, data, evaluation, child_path, parent_score=parent_path)
    child = load(child_path)
    assert child['samples'] == 152
    return {'status': 'MEASURED', 'job': job, 'parent_job': parent_job,
        'value': child['value'], 'parent_value': parent['score'],
        'delta': child['value'] - parent['score'], 'raw_child_and_parent_reexecuted': True,
        'child_report_sha256': sha(child_path), 'parent_report_sha256': sha(parent_path),
        'collection_sha256': sha(directory / 'collected/collection.json'),
        'plan_sha256': sha(directory / 'launch/plan.local.json')}

def measure(job, checker, attempt):
    assert re.fullmatch(r'v26a-(?:g1[a-g]-(?:final|first|c1440)|soup-g1[a-g]-(?:g1[a-g]|first-final))-public-0[12]', job)
    evidence = public_evidence(root, job, g1=True)
    plan, pre, spec, col = evidence
    claim = next(c for c in load(root / 'outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == job)
    collection = load(col / 'collection.json')
    assert claim['status'] == 'done' and claim['kernel_slug'] == collection['kernel_slug']
    assert claim['notebook_version'] == collection['notebook_version'] == 1
    launch = col.parent / 'launch'
    push = load(launch / 'push-result.json')
    assert push['versionNumber'] == 1 and push['ref'].removeprefix('/code/') == claim['kernel_slug']
    assert not any(push.get(k) for k in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
    metadata_path = next(p for p in [launch / 'remote-metadata-v1.json', launch / 'attachment.private.json'] if p.exists())
    assert 'NvidiaTeslaT4' in metadata_path.read_text()
    commit = '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
    source = {name: hashlib.sha256(subprocess.check_output(['git', 'show', commit + ':' + name], cwd=root)).hexdigest()
              for name in OVERLAYS}
    assert all(plan['pins'][name] == pin for name, pin in source.items())
    rule_path = bus / 'C/v26D-D1-independent-review.json'
    rule, _ = controller_review(root, commit, rule_path, sha(rule_path))
    assert rule['status'] == 'GO'
    assert spec['alpha'] == 1 and spec['controller']['recover_empty_search']
    assert spec['controller']['date_table'] and not spec['controller']['untranslated_fallback']
    assert spec['controller']['max_recovery_calls'] == 3
    stage = root / ('work/v27/checker/final-public' if checker else 'work/v27/public') / job
    if attempt > 1:
        stage = stage.with_name(stage.name + f'-r{attempt:02d}')
    stage.mkdir(parents=True, exist_ok=True)
    output = stage / 'public.jsonl'
    validation = assemble(data, [col / 'p0', col / 'p1'], output)
    assert validation['samples'] == 634 and validation['kit_validation_exit'] == 0
    produced = root / 'work/v27/public' / job / 'public.jsonl'
    if checker:
        assert output.read_bytes() == produced.read_bytes()
    samples = read_rows([data / 'public_test/public_test.jsonl'])
    catalog = load(data / 'public_test/public_test_tools_catalog.json')
    seen = {a['id'] for a in load(data / 'train/train_tools_catalog.json')['apps']}
    traces = [col / f'p{i}/public.traces.jsonl' for i in (0, 1)]
    predictions = read_rows([output])
    counts = summarize(predictions, read_rows(traces), samples, catalog, seen, reference_predictions(traces), 't4')[0]
    f5_init = bool(re.search(r'g1[dg]', job))
    reference_job = 'v26a-g1d-first-public-01' if f5_init else 'v26a-g1a-mid-public-01'
    rp, _, rs, rc = public_evidence(root, reference_job, g1=True)
    assert all(plan['pins'][name] == rp['pins'][name] for name in OVERLAYS)
    assert all(spec[k] == rs[k] for k in ('alpha', 'controller', 'asr_sha256', 'base_sha256'))
    reference_score = load(root / 'outputs/public' / (reference_job + '.score.json'))
    reference_file = root / reference_score['file']
    assert sha(reference_file) == reference_score['sha256']
    reference_traces = [rc / f'p{i}/public.traces.jsonl' for i in (0, 1)]
    reference_counts = summarize(read_rows([reference_file]), read_rows(reference_traces), samples, catalog, seen,
        reference_predictions(reference_traces), 't4')[0]
    identities = []
    for item in all_scored():
        other = read_rows([root / item['file']])
        assert set(other) == set(predictions) and len(other) == 634
        assert all(isinstance(other[k].get('state_hash'), str) and other[k]['state_hash'] for k in other)
        identical = sum(predictions[k]['state_hash'] == other[k]['state_hash'] for k in other)
        identities.append({**item, 'samples': 634, 'identical_final_states': identical,
            'identity_pct': identical * 100 / 634, 'under_85pct': identical * 100 < 85 * 634})
    a = raw_a152(job.replace('-public-', '-a152-'), job, stage)
    reasons = []
    for key in ('empty_then_ask', 'read_only_stops'):
        if counts[key] > reference_counts[key]:
            reasons.append(f'{key} {counts[key]} > best scored same-init line {reference_counts[key]}')
    if a['status'] != 'MEASURED':
        reasons.append('Exact matched A152 pending; no §P delivery approval')
    elif a['delta'] < 0:
        reasons.append('§P requires A152 >= parent')
    if any(not row['under_85pct'] for row in identities):
        reasons.append('Final-state identity is >=85% to a scored file')
    score_gate = a['status'] == 'MEASURED' and a['delta'] >= -1.0
    report = {'time': now(), 'job': job, 'status': 'GO' if checker else 'PRODUCED',
        'verdict': 'GO' if checker else None, 'scope': 'Raw measurement and bindings; delivery separately follows §P; no ship approval.',
        'delivery_verdict': ('NO-GO' if reasons else 'GO') if checker else 'AWAIT_CHECKER',
        'delivery_reasons': reasons, 'delivery_policy': 'v27.7 / §P (v27.4)',
        'decision_value': 'Complete same-init checkpoint/soup can change final scored-stack choice before Monday20:30',
        'line': 'F5-init G1' if f5_init else 'F4-init G1', 'score_gate_pass': score_gate,
        'file': str(produced.relative_to(root)), 'sha256': sha(output), 'kit_validation': validation,
        'source_commit': commit, 'source_sha256': source, 'spec': spec, 'checkpoint': plan['g1_checkpoint'],
        'collection_sha256': sha(col / 'collection.json'), 'plan_sha256': sha(launch / 'plan.local.json'),
        'raw_metadata_sha256': sha(metadata_path), 'counters': counts, 'reference_job': reference_job,
        'reference_counters': reference_counts, 'reference_score': reference_score['public_score'],
        'identity_metric': 'Candidate final state_hash equality aligned by ID; no environment files or correctness labels read',
        'scored_identity_comparisons': identities, 'max_scored_identity_pct': max(r['identity_pct'] for r in identities),
        'A152': a, 'producer_metrics_read': False, 'separate_checker': checker,
        'timing_is_delivery_gate': False, 'ship_approval': False, 'public_score': None, 'upload_performed': False}
    if checker:
        target = bus / 'C' / ('v27C-' + job + '-delivery-v277.json')
        assert not target.exists()
        atomic_json(target, report)
        with (bus / 'C/v26-counters.md').open('a') as stream:
            stream.write(markdown_row(report) + '\n')
    else:
        atomic_json(stage / 'measurement.json', report)
    print(json.dumps({k: report[k] for k in ('job', 'status', 'delivery_verdict', 'delivery_reasons', 'max_scored_identity_pct', 'A152')}), flush=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job')
    parser.add_argument('--checker', action='store_true')
    parser.add_argument('--attempt', type=int, default=1)
    args = parser.parse_args()
    measure(args.job, args.checker, args.attempt)
