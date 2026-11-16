"""Audit recorded hinted missing calls; no generation or parameter changes."""
import collections
import json
from pathlib import Path
from lifemate.run_io import atomic_json, timestamp
from r11_rationalize import digest, summarize
from r11_audit_rationalization import read_rollouts

base = Path('outputs/v11-r17-parts012-cpu-01.json')
taxonomy = json.loads(base.read_text())
keys = {(r['id'], r['trial']) for r in taxonomy['details'] if r['missing']}
counts = collections.Counter()
rows = []
hashes = {str(p): digest(p) for p in [base, Path('outputs/v11-r18-terminal-audit-01.py'), Path('src/lifemate/native_agent.py')]}
for i in range(3):
    folder = Path(f'outputs/v11-r3-pilot64-part{i}-01')
    run = json.loads((folder/'run.json').read_text())
    report = json.loads((folder/'report.json').read_text())
    path = folder/'rollouts.jsonl'
    assert digest(path) == report['files_sha256'][str(path)]
    hashes[str(path)] = digest(path)
    records = read_rollouts(path)
    measured = summarize(records, run['ids'])
    assert all(report[k] == v for k,v in measured.items())
    for r in records:
        if (r['id'],r['trial']) not in keys:
            continue
        trace = r['trace']
        events = trace['trace']
        terminal = events[-1] if events else {}
        reason = r['metrics']['stop_reason']
        flags = {
            'final_text': reason == 'final_text',
            'empty_terminal_text': reason == 'final_text' and terminal.get('model_output') == '',
            'one_token_stop': reason == 'final_text' and terminal.get('generated_tokens') == 1 and terminal.get('finish_reason') == 'stop',
            'any_validation_error': any('validation_error' in e for e in events),
            'any_blocked_proposal': any('not_executed' in e for e in events),
            'any_generation_length_limit': any(e.get('finish_reason') == 'length' for e in events),
            'any_soft_stop_request': any(e.get('soft_stop_requested') for e in events),
            'recorded_timeout': bool(r['metrics']['timed_out']),
            'has_remaining_turns': terminal.get('step', trace['generation_turn_budget'])+1 < trace['generation_turn_budget'],
            'has_remaining_calls': len(r['prediction']['tool_calls']) < trace['call_budget'],
            'has_remaining_wall_seconds': r['metrics']['elapsed_seconds'] < run['timeout'] - 3,
            'zero_actual_calls': not r['prediction']['tool_calls'],
        }
        counts.update({k: int(v) for k,v in flags.items()})
        prompts = [e['prompt_tokens'] for e in events if isinstance(e.get('prompt_tokens'),int)]
        rows.append({'id':r['id'],'trial':r['trial'],'reason':reason,'flags':flags,
            'maximum_prompt_tokens':max(prompts,default=0),'terminal_step':terminal.get('step'),
            'actual_calls':len(r['prediction']['tool_calls']),'elapsed_seconds':r['metrics']['elapsed_seconds'],
            'terminal_generated_tokens':terminal.get('generated_tokens')})
assert len(rows) == len(keys) == 70
out = Path('outputs/v11-r18-terminal-audit-01.json')
assert not out.exists()
report = {'time':timestamp(),'sources':len({r['id'] for r in rows}),'missing_call_rollouts':len(rows),'counts':dict(counts),
    'maximum_prompt_tokens':max(r['maximum_prompt_tokens'] for r in rows),'details':rows,'input_sha256':hashes,
    'scope':'Recorded train48 only; one-token stop is an observed terminal pattern, not proof of cause or repair. Correlated four rollouts per source. No full64 decision.'}
atomic_json(out,report)
print(json.dumps({k:v for k,v in report.items() if k not in ['details','input_sha256']}))
