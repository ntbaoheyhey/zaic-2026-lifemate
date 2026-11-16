"""Compare the exact baked BEST qualification with its retained public run."""
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

repo = Path.cwd()
sys.path[:0] = [str(repo/'scripts'), str(repo/'src')]
from v21_baked_smoke import validate, sha
from v20_score_g0 import collect_panel
from submission_entrypoint import validate_predictions
from submission_format import public_inputs, validate_rows

job = 'v21-a035-best-cuda20-01'
prepared = repo/'kaggle/jobs'/job
collected = repo/'outputs/kaggle'/job/'collected'
output = repo/'outputs/handoff/v20'/(job+'-verdict')
assert not output.exists(), 'Retain an existing qualification verdict'
load = lambda p: json.loads(Path(p).read_text())
plan_path = prepared/'plan.local.json'
plan = load(plan_path)
validate(plan)
collection = load(collected/'collection.json')
wall = load(collected/'wall-result.json')
assert collection['job'] == job and collection['remote_status'] == 'COMPLETE'
assert collection['cap_pass'] and collection['gpu_hours_actual'] <= 1
assert wall['exit_code'] == 0 and wall['hard_budget_seconds'] == 3600
for name, expected in collection['files_sha256'].items():
    assert sha(collected/name) == expected
provenance = load(collected/'input-provenance.json')
assert provenance['job'] == job and provenance['plan_sha256'] == sha(plan_path)
assert provenance['package_sha256'] == plan['package_sha256']
assert provenance['release_sha256'] == plan['release_sha256']
assert provenance['weight_sha256'] == {n:r['sha256'] for n,r in plan['weights'].items()}
assert provenance['python_socket_guard'] and not provenance['training'] and not provenance['promotion']
assert sha(collected/'release.json') == plan['release_sha256']
release = load(collected/'release.json')
assert release['best_id'] == plan['best_id']
inputs = [json.loads(line) for line in (prepared/'assets/public-input/data/public_test/public_test.jsonl').read_text().splitlines()]
ids = [r['id'] for r in inputs]
assert len(ids) == 20 and hashlib.sha256('\n'.join(ids).encode()).hexdigest() == plan['ids_sha256']
panel = collect_panel([collected/'public.jsonl'], ids)
assert panel['complete'] and panel['expected'] == 20
actual = [panel['predictions'][ident] for ident in ids]
traces = [panel['traces'][ident] for ident in ids]
journal = validate_predictions(actual, traces, ids)
assert journal['unknown_state_hashes'] == 0
_, shape, catalog = public_inputs(Path(os.environ['LIFEMATE_DATA_ROOT']))
formatted = validate_rows(actual, ids, shape, catalog)
assert formatted['status'] == 'PASS'
reference_path = repo/'outputs/submissions/v18-w1-a035-01/predictions.jsonl'
reference = {r['id']:r for r in (json.loads(x) for x in reference_path.read_text().splitlines())}
reference_traces = {r['id']:r for r in (json.loads(x) for x in reference_path.with_suffix('.traces.jsonl').read_text().splitlines())}
source_score = load(reference_path.parent/'public-score.json')
assert source_score['submission_sha256'] == sha(reference_path.parent/'submission.jsonl')
differences = []
for ident in ids:
    a, b = panel['predictions'][ident], reference[ident]
    if a != b:
        at, bt = panel['traces'][ident], reference_traces[ident]
        differences.append({'id':ident,'changed_fields':[k for k in sorted(set(a)|set(b)) if a.get(k)!=b.get(k)],'reference_seconds':bt.get('elapsed_seconds'),'qualification_seconds':at.get('elapsed_seconds'),'reference_timed_out':bt.get('timed_out'),'qualification_timed_out':at.get('timed_out'),'reference_stop':bt.get('stop_reason'),'qualification_stop':at.get('stop_reason'),'execution_error':at.get('execution_error')})
errors = sum(bool(r.get('execution_error')) for r in traces)
report = {'time':datetime.datetime.now().astimezone().isoformat(),'job':job,'best_id':plan['best_id'],'samples':20,'exact_matches':20-len(differences),'all_predictions_match':not differences,'differences':differences,'execution_errors':errors,'timeouts':sum(bool(r.get('timed_out')) for r in traces),'official_format':formatted,'journal':journal,'python_socket_guard':True,'os_network_namespace_isolated':False,'reference_sha256':sha(reference_path),'output_sha256':sha(collected/'public.jsonl'),'plan_sha256':sha(plan_path),'package_sha256':plan['package_sha256'],'collection_sha256':sha(collected/'collection.json'),'gpu_hours_actual':collection['gpu_hours_actual'],'gpu_smoke_passed':not differences and errors==0,'full_weight_bearing_docker_qualified':False,'shipping_candidate':False,'promotion':False}
output.mkdir()
(output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
