import json
from pathlib import Path
from statistics import mean
from render_fewshot_training import digest, verify_paths
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp
p=Path('outputs/v11-r6-agent-train16-01');out=Path('outputs/v11-r6-completion-audit-01.json');assert not out.exists()
report=json.loads((p/'report.json').read_text());plan=json.loads(Path('outputs/v11-r6-agent-train16-plan-01.json').read_text());run=json.loads(Path(str(p)+'-supervisor/run.json').read_text())
verify_paths(report['files_sha256']);verify_paths(plan['input_sha256']);verify_paths(plan['runtime_hashes'])
assert report['plan_sha256']==digest('outputs/v11-r6-agent-train16-plan-01.json')
assert report['status']==run['status']=='complete' and run['returncode']==0 and report['samples']==16
traces={};preds={};details={};counts={};durations={}
for arm in plan['arms']:
    traces[arm]=read_jsonl(p/f'{arm}.traces.jsonl');preds[arm]=read_jsonl(p/f'{arm}.jsonl');metrics=json.loads((p/f'{arm}.metrics.json').read_text());details[arm]={r['id']:r for r in metrics['details']}
    assert [r['id'] for r in traces[arm]]==[r['id'] for r in preds[arm]]==plan['ids']
    assert all(r['hash_valid'] and not r['execution_error'] for r in metrics['details'])
    for pred,trace in zip(preds[arm],traces[arm]):
        assert trace['watchdog_seconds']==30 and not trace['watchdog_fired']
        assert [t['executed'] for t in trace['trace'] if 'executed' in t]==pred['tool_calls']
        assert trace['executed_call_count']==len(pred['tool_calls'])
    counts[arm]=sum(len(r['tool_calls']) for r in preds[arm])
    durations[arm]={'mean_pipeline_seconds':mean(t['pipeline_elapsed_seconds'] for t in traces[arm]),'max_pipeline_seconds':max(t['pipeline_elapsed_seconds'] for t in traces[arm])}
audio={arm:[(t['id'],s['audio'],s['text']) for t in ts for s in t['asr_segments']] for arm,ts in traces.items()}
changed=[{'id':sid,'control':details['control'][sid]['score_with_recorded_timeouts'],'alternative':details['alternative'][sid]['score_with_recorded_timeouts']} for sid in plan['ids'] if details['control'][sid]['score_with_recorded_timeouts'] != details['alternative'][sid]['score_with_recorded_timeouts']]
owner=Path('outputs/handoff/mac-model.lockdir/owner.json');owner=json.loads(owner.read_text()) if owner.exists() else None
assert owner is None or owner.get('job')!=plan['job']
result={'time':timestamp(),'status':'verified-complete-reject-fixed-arm','samples':16,'actual_calls':counts,'all32_state_hash_valid':True,'primary_asr_segments_equal':audio['control']==audio['alternative'],'asr_segments_per_arm':{a:len(v) for a,v in audio.items()},'same_call_sequences':sum(a['tool_calls']==b['tool_calls'] for a,b in zip(preds['control'],preds['alternative'])),'changed_scores':changed,'durations_descriptive_mac_only':durations,'paired':report['paired'],'passes_gate':report['passes_gate'],'own_mac_lock_released':True,'input_sha256':{str(f):digest(f) for f in [p/'report.json',Path(str(p)+'-supervisor/run.json'),Path('outputs/v11-r6-agent-train16-plan-01.json'),Path('outputs/v11-r6-completion-audit-01.py')]},'decision':'No heldout150, no sweep, no P candidate; fixed sampled transcript branch fails preregistered phase2 gate.'}
assert not result['passes_gate'];atomic_json(out,result)
print(json.dumps(result))
