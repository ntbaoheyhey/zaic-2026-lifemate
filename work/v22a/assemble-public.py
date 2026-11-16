"""Harvest existing predictions without inference or public-performance gates."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path[:0] = ['scripts', 'src']
from lifemate.data import read_jsonl
from make_submission import make_submission
from submission_entrypoint import validate_predictions
from submission_format import public_inputs
from validate_submission import validate

root = Path(os.environ['LIFEMATE_DATA_ROOT'])
bus = Path('outputs/handoff/v22')
ids, _, _ = public_inputs(root)
for cursor, alpha, tag in [(960, 1, ''), (720, 1, ''), (720, .7, '-a070')]:
    name = f'v22-c2-c{cursor}-alpha{alpha:g}-public'
    target = Path('outputs/public') / (name + '.jsonl')
    report_path = bus / (name + '.validation.json')
    if report_path.exists():
        print(json.dumps({'file': str(target), 'status': 'ALREADY_VALIDATED'}))
        continue
    jobs = [f'v21-c2-c{cursor}{tag}-public-p{i}-01' for i in (0, 1)]
    if not all((Path('outputs/kaggle') / j / 'collected/collection.json').is_file() for j in jobs):
        print(json.dumps({'file': str(target), 'status': 'WAITING_FOR_COLLECTION'}))
        continue
    predictions, traces, evidence = [], [], []
    for i, job in enumerate(jobs):
        collected = Path('outputs/kaggle') / job / 'collected'
        receipt = json.loads((collected / 'collection.json').read_text())
        run = json.loads((collected / 'public.run.json').read_text())
        assert receipt['remote_status'] == 'COMPLETE'
        assert run['status'] == 'complete' and run['samples'] == 317
        pred = read_jsonl(collected / 'public.jsonl')
        trace = read_jsonl(collected / 'public.traces.jsonl')
        validate_predictions(pred, trace, ids[i * 317:(i + 1) * 317])
        predictions.extend(pred)
        traces.extend(trace)
        evidence.append({'job': job, 'predictions_sha256': hashlib.sha256((collected / 'public.jsonl').read_bytes()).hexdigest()})
    validate_predictions(predictions, traces, ids)
    merged = Path('work/v22a') / (name + '.jsonl')
    merged.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in predictions))
    trace_path = merged.with_suffix('.traces.jsonl')
    trace_path.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in traces))
    made = make_submission(merged, target, root)
    checked = validate(target, root, traces=trace_path)
    assert made['status'] == checked['status'] == 'PASS' and made['do_nothing_fills'] == 0
    command = [sys.executable, '-m', 'zaic_tools', '--split', 'public_test', '--root', str(root), '--validate', str(target.resolve())]
    official = subprocess.run(command, cwd=root / 'public_test', capture_output=True, text=True)
    (bus / (name + '.kit.log')).write_text(official.stdout + official.stderr)
    assert official.returncode == 0, official.stdout + official.stderr
    now = datetime.datetime.now().astimezone().isoformat()
    report = {'session': 'A', 'time': now, 'file': str(target), 'status': 'READY_FOR_USER_UPLOAD', 'checkpoint': f'C2-c{cursor}', 'alpha': alpha, 'samples': 634, 'empty': sum(not r['tool_calls'] for r in predictions), 'timeouts': sum(t['timed_out'] for t in traces), 'watchdog': 30, 'asr': 'ASR2', 'sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'source_evidence': evidence, 'kit_validation_exit': official.returncode, 'public_score': None, 'no_new_inference': True}
    report_path.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report), flush=True)
