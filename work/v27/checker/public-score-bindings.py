"""Reassemble raw public shards and verify each reported score's exact stack."""
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src'), str(root / '.worktrees/v26d/scripts'),
               str(Path.home() / '.codex/worktrees/c-asr/zaic/scripts')]
from v22_public import assemble
from v26a_public_results import public_evidence
from v26a_measure import OVERLAYS
from v26_counters import read_rows, reference_predictions, summarize

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

draft_path = root / 'work/v27/score-bindings/draft.json'
draft = json.loads(draft_path.read_text())
data = Path.home() / 'Downloads/train+public_test'
samples = read_rows([data / 'public_test/public_test.jsonl'])
catalog = json.loads((data / 'public_test/public_test_tools_catalog.json').read_text())
seen = {a['id'] for a in json.loads((data / 'train/train_tools_catalog.json').read_text())['apps']}
outrows = []
for row in draft['rows']:
    job = row['job']
    plan, pre, spec, collected = public_evidence(root, job, g1=job.startswith('v26a'))
    report_path = root / row['user_report_copy']
    reported = json.loads(report_path.read_text())
    assert sha(report_path) == row['user_report_sha256']
    assert reported['public_score'] == row['public_score'] and reported['job'] == job
    output = root / 'work/v27/score-bindings' / (job + '-reassembled.jsonl')
    assert not output.exists()
    kit = assemble(data, [collected / 'p0', collected / 'p1'], output)
    assert kit['samples'] == 634 and kit['kit_validation_exit'] == 0
    assert sha(output) == reported['sha256'] == row['sha256'] == sha(root / row['file'])
    assert spec == row['spec'] and sha(collected / 'collection.json') == row['collection_sha256']
    source = {n: hashlib.sha256(subprocess.check_output(['git', 'show', row['controller_commit'] + ':' + n], cwd=root)).hexdigest() for n in OVERLAYS}
    assert source == row['source_sha256'] and all(plan['pins'][n] == pin for n, pin in source.items())
    assert plan.get('g1_checkpoint') == row['checkpoint']
    traces = [collected / f'p{i}/public.traces.jsonl' for i in (0, 1)]
    counts = summarize(read_rows([output]), read_rows(traces), samples, catalog, seen, reference_predictions(traces), 't4')[0]
    assert counts['timeouts_at_50s'] == row['timeouts_at_50s']
    assert counts['samples_over_27_5s_on_t4'] == row['T4_samples_over_27_5s']
    cpath = root / row['checker']
    assert sha(cpath) == row['checker_sha256']
    prior = json.loads(cpath.read_text())
    assert prior['status'] == 'GO' and prior['sha256'] == sha(output)
    assert prior['A152']['delta'] >= -1.0
    outrows.append({'job': job, 'sha256': sha(output), 'user_reported_score': reported['public_score'],
                    'controller_commit': row['controller_commit'], 'spec': spec,
                    'checkpoint': plan.get('g1_checkpoint'), 'kit_samples': 634,
                    'counts': counts, 'score_correctness_independently_verified': False,
                    'score_source': 'Preserved user report recorded by reviewer; no portal access',
                    'delivery_checker_sha256': sha(cpath), 'user_report_sha256': sha(report_path)})
    print(json.dumps({'job': job, 'raw_binding': 'PASS', 'public_score': reported['public_score']}), flush=True)
target = root / 'outputs/handoff/v22/C/v27C-public-score-bindings.json'
assert not target.exists()
target.write_text(json.dumps({'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
                             'scope': 'Exact scored file and model/source binding; Docker parity remains required.',
                             'draft_sha256': sha(draft_path), 'rows': outrows,
                             'raw_shards_reassembled': True, 'producer_metrics_reused': False}, indent=2) + '\n')
