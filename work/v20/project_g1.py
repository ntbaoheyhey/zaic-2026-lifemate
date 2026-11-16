"""Summarize collected G0 optimizer evidence and G1 throughput without new gates."""
import argparse,datetime,json,math,statistics
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--job',required=True,choices=['v20-g0-a-01','v20-g0-b-01']);p.add_argument('--collected',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();assert not a.output.exists()
training=list(a.collected.rglob('training.json'));steps=list(a.collected.rglob('steps.jsonl'));assert len(training)==len(steps)==1
record=json.loads(training[0].read_text());records=[json.loads(s) for s in steps[0].read_text().splitlines()]
arm='G0-A' if '-a-' in a.job else 'G0-B';data=Path('outputs/handoff/v20/g0-data-03')/(arm+'.jsonl');lengths={r['id']:len(r['input_ids']) for r in map(json.loads,data.read_text().splitlines())}
assert len({r['attempt'] for r in records})==len(records)
measured=records[1:];elapsed=records[-1]['seconds']-records[0]['seconds'] if len(records)>1 else None
tokens=sum(lengths[r['source']] for r in measured);rate=tokens/elapsed if elapsed and elapsed>0 else None
load_and_first_step=records[0]['seconds'] if records else None
g1=json.loads(Path('outputs/handoff/v20/g1-manifest-01/report.json').read_text())['templates'][arm]
projections={str(epoch):(load_and_first_step+epoch*g1['tokens']/rate if rate else None) for epoch in [2,3]}
nonfinite=[r['attempt'] for r in records if not all(math.isfinite(r[k]) for k in ['loss','lr','grad_norm'])]
b_norms={k:v for k,v in record['adapter_norms'].items() if 'lora_B' in k}
r={'time':datetime.datetime.now().astimezone().isoformat(),'job':a.job,'arm':arm,'attempts':record['attempts'],'successful_updates':record['updates'],'skipped_steps':record['skipped_steps'],'epoch_history':record['epochs'],'lr_range':[min(r['lr'] for r in records),max(r['lr'] for r in records)] if records else None,'nonfinite_attempts_descriptive':nonfinite,'lora_B_tensors':len(b_norms),'lora_B_nonzero':sum(math.isfinite(x) and x>0 for x in b_norms.values()),'zero_or_nonfinite_B':[k for k,x in b_norms.items() if not math.isfinite(x) or x<=0],'measured_tokens_per_second_excluding_load':rate,'projected_train_seconds':projections,'epochs_fitting11h':[e for e,s in projections.items() if s and s<=39600],'limitations':'Projection from G0 token mix; excludes checkpoint/evaluation overhead, so not launch authorization. Skips and nonfinite norms are descriptive; keep fixed G0 gates.','launch_authorized':False,'evidence':[str(training[0]),str(steps[0]),str(data),'outputs/handoff/v20/g1-manifest-01/report.json']}
a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:r[k] for k in ['job','successful_updates','skipped_steps','measured_tokens_per_second_excluding_load','epochs_fitting11h']}))
