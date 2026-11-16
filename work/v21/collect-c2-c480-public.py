"""Validate a newly measured v21 public candidate once with the frozen S2 rule."""
import base64
import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path

repo = Path.cwd()
sys.path[:0] = [str(repo / 'scripts'), str(repo / 'src')]
from v208_public import require_reference, fit_receipt
from v208_public_worker import validate_plan, sha
from v20_g1_evaluate import inference_stack
from v2010_g3 import checked_collection
from v18_gate_funnel import s2_metrics, s2_gate
from submission_entrypoint import validate_predictions
from submission_format import public_inputs
from make_submission import make_submission
from validate_submission import validate
from lifemate.data import read_jsonl, tools_from_catalog

load = lambda p: json.loads(Path(p).read_text())
data = Path(os.environ['LIFEMATE_DATA_ROOT'])
alpha=sys.argv[1]
assert alpha in {'100','070'}
family='c2-c480'
tag='' if alpha=='100' else '-a070'
work=repo/'work/v21'/f'{family}-public-a{alpha}'
output=repo/'outputs/submissions'/f'v21-{family}{tag}-public-01'
assert not output.exists(), 'Retain an existing public verdict; never repeat or overwrite'
reference_path = work / 'reference.json'
reference = load(reference_path)
spec_path=repo/'outputs/kaggle'/f'v21-{family}{tag}-a152-01/collected/g1-spec.json'
spec = require_reference(reference, spec_path, work / 'source')
assert reference['s2_disaster_pending'] is True
quality_path=repo/'outputs/handoff/v20'/f'v21-{family}{tag}-a152-01-verdict/report.json'
original=load(quality_path)
assert original['status']=='V21_AUDIO_PUBLIC_CANDIDATE' and original['public_candidate'] is True
assert original['panels']['A152']['score']>=34.4 and original['panels']['A152']['execution_errors']==0
assert reference['quality_report_sha256']==sha(quality_path)
control_path=repo/'work/v2010-i22-fallback/s2-control.json'
control = load(control_path)
assert control['candidate_measured'] is False and control['no_training_use'] is True
assert control['margins'] == {'empty':6, 'timeouts':4, 'schema_rejections':2, 'execution_errors':0}
for name, expected in control['evidence_sha256'].items():
    assert sha(repo / name) == expected
inputs = read_jsonl(data / 'public_test/public_test.jsonl')
ids, _, _ = public_inputs(data)
assert len(ids) == 634 and ids == [r['id'] for r in inputs]
assert sha(data / 'public_test/public_test.jsonl') == control['selection']['original_dataset_sha256']
predictions, traces, evidence = [], [], []
for index in (0, 1):
    job = f'v21-{family}{tag}-public-p{index}-01'
    prepared = repo / 'kaggle/jobs' / job
    collected = repo / 'outputs/kaggle' / job / 'collected'
    plan_path = prepared / 'plan.local.json'
    plan = load(plan_path)
    validate_plan(plan)
    receipt = checked_collection(collected)
    wall = load(collected / 'wall-result.json')
    assert receipt['job'] == job and receipt['remote_status'] == 'COMPLETE'
    assert wall['exit_code'] == 0 and wall['hard_budget_seconds'] == plan['hard_wall_seconds']
    assert max(receipt['gpu_hours_actual'] * 3600, wall['elapsed_seconds']) <= plan['hard_wall_seconds']
    assert base64.b64decode(plan['files']['reference.json'], validate=True) == reference_path.read_bytes()
    assert base64.b64decode(plan['files']['spec.json'], validate=True) == spec_path.read_bytes()
    assert all(plan['pins'][name] == expected for name, expected in reference['source_sha256'].items())
    provenance = load(collected / 'input-provenance.json')
    assert provenance['job'] == job and provenance['plan_sha256'] == sha(plan_path)
    assert provenance['file_pins'] == plan['pins'] and provenance['training'] is False
    assert provenance['input_archive_sha256'] == plan['input_archive_sha256']
    assert provenance['reference_sha256'] == sha(reference_path)
    manifest_path = prepared / 'public-input/manifest.json'
    manifest = load(manifest_path)
    assert sha(manifest_path) == plan['input_manifest_sha256']
    run = load(collected / 'public.run.json')
    expected_run = {'status':'complete', 'mode':'live-audio', 'split':'public_test',
                    'samples':317, 'index':index, 'count':2,
                    'reference_sha256':sha(reference_path), 'spec_sha256':sha(spec_path),
                    'bundle_sha256':sha(manifest_path), 'source_sha256':reference['source_sha256'],
                    'fit_receipt':fit_receipt(spec), 'stack':inference_stack(spec),
                    'runner_sha256':plan['pins']['scripts/v208_public.py']}
    assert all(run.get(k) == v for k, v in expected_run.items())
    selected = ids[317 * index:317 * (index + 1)]
    assert manifest['selection_sha256'] == hashlib.sha256('\n'.join(selected).encode()).hexdigest()
    pred = read_jsonl(collected / 'public.jsonl')
    trace = read_jsonl(collected / 'public.traces.jsonl')
    checked = validate_predictions(pred, trace, selected)
    assert checked['unknown_state_hashes'] == 0
    for item in trace:
        assert item['watchdog_seconds'] == 30
        assert item.get('fit_receipt') == fit_receipt(spec) or item.get('timed_out') or item.get('execution_error')
    predictions.extend(pred)
    traces.extend(trace)
    evidence.append({'job':job, 'gpu_hours_actual':receipt['gpu_hours_actual'],
                     'plan_sha256':sha(plan_path), 'collection_sha256':sha(collected / 'collection.json'),
                     'predictions_sha256':sha(collected / 'public.jsonl'),
                     'traces_sha256':sha(collected / 'public.traces.jsonl'),
                     'run_sha256':sha(collected / 'public.run.json')})
assert len(predictions) == len(traces) == 634
validate_predictions(predictions, traces, ids)
apps = sorted({k.split('.')[0] for k in tools_from_catalog(data, 'train') if '.' in k and k != 'sys.ask_missing_info'})
overall = s2_metrics(predictions, traces, inputs, apps, ids)
frozen = set(control['frozen_ids'])
pick = lambda rows: [r for r in rows if r['id'] in frozen]
candidate = s2_metrics(pick(predictions), pick(traces), pick(inputs), apps, control['frozen_ids'])
gate = s2_gate(control['metrics'], candidate)
report = {'time':datetime.now().astimezone().isoformat(), 'samples':634,
          'status':'READY_FOR_USER_UPLOAD' if gate['passed'] and overall['execution_errors'] == 0 else 'PUBLIC_DISASTER_FAIL',
          's2_control_sha256':sha(control_path), 's2_candidate':candidate, 's2_gate':gate,
          'overall':overall, 'source_evidence':evidence, 'public_score':None,
          'portal_submitted':False, 'promotion':False, 'audio_verdict':original['status'],'audio_score':original['panels']['A152']['score'],
          'public_qualification_pending':True}
output.mkdir(parents=True)
for name, rows in [('predictions.jsonl', predictions), ('predictions.traces.jsonl', traces)]:
    (output / name).write_text(''.join(json.dumps(r, ensure_ascii=False, allow_nan=False) + '\n' for r in rows))
if report['status'] == 'READY_FOR_USER_UPLOAD':
    made = make_submission(output / 'predictions.jsonl', output / 'submission.jsonl', data)
    checked = validate(output / 'submission.jsonl', data, traces=output / 'predictions.traces.jsonl')
    assert made['status'] == checked['status'] == 'PASS' and made['do_nothing_fills'] == 0
    report.update(make_submission=made, validate_submission=checked, submission_sha256=sha(output / 'submission.jsonl'))
(output / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k:report[k] for k in ['status','samples','s2_candidate','s2_gate','public_score','promotion']}))
