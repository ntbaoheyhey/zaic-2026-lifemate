"""Validate and package the single authorized trial without inspecting its content."""
import hashlib
import json
import os
from pathlib import Path
import sys

sys.path[:0]=['scripts','src']
from kaggle_public_shards import require_public_reference
from make_submission import make_submission
from submission_entrypoint import validate_predictions
from submission_format import public_inputs,read_rows
from validate_submission import validate

job=Path('outputs/kaggle/v7-a-pub-asr2-trial-01')
root=os.environ['LIFEMATE_DATA_ROOT']
result=job/'results'
prepared=json.loads((job/'run.json').read_text())
plan=json.loads((job/'payload/public-plan.json').read_text())
gate=json.loads((job/'payload/gate-run.json').read_text())
report=json.loads((job/'payload/gate-report.json').read_text())
require_public_reference(gate,report,prepared['trial_authorization'])
assert prepared['trial_authorization']['job_id']==job.name
assert plan['quality_gate_passed'] is False
assert plan['selection']['count']==1 and plan['selection']['samples']==634
ids,spec,catalog=public_inputs(root)
assert len(ids)==634
source=result/'predictions.jsonl'
traces_path=result/'predictions.traces.jsonl'
predictions=read_rows(source)
traces=read_rows(traces_path)
run=json.loads((result/'predictions.run.json').read_text())
summary=json.loads((result/'predictions.summary.json').read_text())
assert run['status']=='complete' and run['mode']=='live-audio-test' and run['samples']==634
assert run['config']['split']=='public_test' and run.get('transcripts_sha256') is None
assert run['selection_sha256']==plan['selection']['selection_sha256']==hashlib.sha256('\n'.join(ids).encode()).hexdigest()
assert run['dataset_sha256']==plan['selection']['dataset_sha256']
assert hashlib.sha256((Path(root)/'public_test/public_test.jsonl').read_bytes()).hexdigest()==plan['selection']['original_dataset_sha256']
assert json.loads((result/'public-plan.json').read_text())==plan
assert hashlib.sha256((result/'package.json').read_bytes()).hexdigest()==gate['config']['package_sha256']
for key in ['source_sha256','models']:
    assert run[key]==gate[key], 'Frozen source/model differs'
for key in ['controller','device','package_sha256']:
    assert run['config'][key]==gate['config'][key], 'Frozen runtime differs'
validated=validate_predictions(predictions,traces,ids)
assert validated['unknown_state_hashes']==0
assert not any(t.get('execution_error') or t.get('pending_tool_call') is not None or t.get('watchdog_seconds')!=30 or t.get('watchdog_kind')!='spawn-process-sigkill' for t in traces)
assert summary['samples']==634 and summary['execution_errors']==0 and summary['uncertain_tool_calls']==0
out=job/'validated-submission'
out.mkdir(exist_ok=False)
path=out/'submission.jsonl'
made=make_submission(source,path,root)
assert made['do_nothing_fills']==0 and made['status']=='PASS'
checked=validate(path,root,traces=traces_path)
assert checked['status']=='PASS'
timeouts=sum(bool(t.get('timed_out')) for t in traces)
assert timeouts==summary['timeouts']==checked['timeouts']
zero=sum(not row['tool_calls'] for row in predictions)
description="LifeMate C1+L3+E5+L5+ASR2: Qwen3.5-4B FP16 (original LLM) and fine-tuned Qwen3-ASR-0.6B epoch2 checkpoint792 FP16; native controller, original-train few-shot budget2048, repeated-call blocking, min-generation3s. Kaggle Tesla T4, offline inference, hard30s watchdog including ASR. Single user-authorized trial without passing the CUDA quality gate; all634 samples, actual calls preserved, no missing-row fills."
assert len(description)<=800
(out/'description.txt').write_text(description+'\n')
(out/'description.vi.txt').write_text('Bản thử duy nhất được người dùng cho phép khi chưa qua cổng CUDA. Giữ BEST ASR2 FP16 và LLM gốc; đủ634 mẫu, giữ nguyên call thực, không điền mẫu thiếu. Người dùng tự nộp portal.\n')
aggregate={'id':job.name,'platform':'kaggle','gpu':run['config']['device']['gpu_name'],'dtype':run['config']['device']['dtype'],'samples':634,'timeouts':timeouts,'zero_call_samples':zero,'do_nothing_fills':0,'quality_gate_passed':False,'ungated_trial':True,'provenance_verified':True,'make_submission':made,'validate_submission':checked,'submission':str(path),'comparison_to_pub_l5_01':{'baseline_timeouts':5,'baseline_zero_call_samples':149,'timeout_delta':timeouts-5,'zero_call_delta':zero-149},'model_inference_on_mac':False,'portal_submission_performed':False}
(out/'summary.json').write_text(json.dumps(aggregate,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(aggregate,ensure_ascii=False))
