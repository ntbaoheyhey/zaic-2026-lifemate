"""Produce or separately check the matched F5 public reference from raw shards."""
import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / p) for p in ('scripts', 'src', '.worktrees/v26d/scripts')]
sys.path.append(str(Path.home() / '.codex/worktrees/c-asr/zaic/scripts'))
from lifemate.run_io import atomic_json
from v22_public import assemble
from v26a_public_results import public_evidence
from v26a_measure import OVERLAYS
from v26_counters import read_rows, reference_predictions, summarize, markdown_row

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--checker', action='store_true')
args = parser.parse_args()
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
job = 'v26d-f5-public-recovery-date-v27-01'
plan, pre, spec, col = public_evidence(root, job, g1=False)
claim = next(c for c in load(root / 'outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == job)
collection = load(col / 'collection.json')
assert claim['status'] == 'done' and collection['kernel_slug'] == claim['kernel_slug']
assert collection['notebook_version'] == claim['notebook_version'] == 1
launch = col.parent / 'launch'
push = load(launch / 'push-result.json')
assert push['versionNumber'] == 1 and push['ref'].removeprefix('/code/') == claim['kernel_slug']
commit = '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
source = {name: hashlib.sha256(subprocess.check_output(['git', 'show', commit + ':' + name], cwd=root)).hexdigest()
          for name in OVERLAYS}
assert all(plan['pins'][name] == pin for name, pin in source.items())
reference_spec = load(root / 'outputs/handoff/v22/C/v27C-F5-matched-reference-A152.json')['spec']
assert spec == reference_spec
stage = root / ('work/v27/checker' if args.checker else 'work/v27/public') / job
output = stage / 'public.jsonl'
validation = assemble(Path.home() / 'Downloads/train+public_test', [col / 'p0', col / 'p1'], output)
data = Path.home() / 'Downloads/train+public_test'
traces = [col / f'p{i}/public.traces.jsonl' for i in (0, 1)]
samples = read_rows([data / 'public_test/public_test.jsonl'])
catalog = load(data / 'public_test/public_test_tools_catalog.json')
seen = {a['id'] for a in load(data / 'train/train_tools_catalog.json')['apps']}
cn4job = 'v26d-f4-public-recovery-03'
cn4traces = [root / f'outputs/kaggle/{cn4job}/collected/p{i}/public.traces.jsonl' for i in (0, 1)]
counts, _ = summarize(read_rows([output]), read_rows(traces), samples, catalog, seen,
                      reference_predictions(traces), 't4')
versus_cn4, _ = summarize(read_rows([output]), read_rows(traces), samples, catalog, seen,
                          reference_predictions(cn4traces), 't4')
report = {'time': datetime.now().astimezone().isoformat(), 'job': job,
    'status': 'GO_REFERENCE_ONLY' if args.checker else 'PRODUCED',
    'verdict': 'GO' if args.checker else None,
    'file': str((root / 'work/v27/public' / job / 'public.jsonl').relative_to(root)),
    'sha256': sha(output), 'kit_validation': validation, 'counters': counts,
    'counters_vs_CN4': versus_cn4, 'spec': spec, 'source_commit': commit,
    'source_sha256': source, 'collection_sha256': sha(col / 'collection.json'),
    'plan_sha256': sha(launch / 'plan.local.json'),
    'producer_metrics_read': False, 'separate_checker': args.checker,
    'scope': 'Matched F5 recovery/date reference only; not a public delivery or ship candidate.'}
if args.checker:
    produced = root / 'work/v27/public' / job / 'public.jsonl'
    assert output.read_bytes() == produced.read_bytes()
    target = root / 'outputs/handoff/v22/C/v27C-F5-matched-reference-public.json'
    assert not target.exists()
    atomic_json(target, report)
    with (root / 'outputs/handoff/v22/C/v26-counters.md').open('a') as stream:
        stream.write(markdown_row(report) + '\n')
else:
    atomic_json(stage / 'measurement.json', report)
print(json.dumps({k: report[k] for k in ('job', 'status', 'sha256', 'counters')}))
