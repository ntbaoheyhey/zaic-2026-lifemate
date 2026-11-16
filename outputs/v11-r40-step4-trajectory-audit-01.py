"""Explain score-neutral complete step4 changes without rerunning inference."""
import json
from pathlib import Path
from collections import Counter

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp
from r11_rationalize import digest
from render_fewshot_training import verify_paths

comparison = Path('outputs/v11-r5-step4-h150-comparison-01.json')
report = json.loads(comparison.read_text())
verify_paths(report['input_sha256'])
control_dir = Path('outputs/v11-r5-main-h150-complete-01')
verify_paths(json.loads((control_dir/'report.json').read_text())['files_sha256'])
paths = [control_dir/'predictions.jsonl', Path('outputs/v11-r5-step4-h150-e5-30s-01.jsonl'), control_dir/'traces.jsonl', Path('outputs/v11-r5-step4-h150-e5-30s-01.traces.jsonl')]
control, candidate, control_traces, candidate_traces = [{r['id']:r for r in read_jsonl(p)} for p in paths]
cm = {r['id']:r for r in json.loads((control_dir/'metrics.json').read_text())['details']}
am = {r['id']:r for r in report['candidate_metrics']['details']}
assert len(control)==150 and control.keys()==candidate.keys()==control_traces.keys()==candidate_traces.keys()

def relation(a,b):
    if a==b:return 'identical'
    if a[:len(b)]==b:return 'candidate_shorter_prefix'
    if b[:len(a)]==a:return 'candidate_longer_prefix'
    return 'different_common_prefix'

rows=[]
for sid in control:
    a,b=control[sid],candidate[sid]
    at,bt=control_traces[sid],candidate_traces[sid]
    calls=relation(a['tool_calls'],b['tool_calls'])
    generation=relation([s['model_output'] for s in at['trace'] if 'model_output' in s], [s['model_output'] for s in bt['trace'] if 'model_output' in s])
    row={'id':sid,'calls_relation':calls,'model_output_relation':generation,'state_hash_identical':a['state_hash']==b['state_hash'],'control_state_match':cm[sid]['state_match'],'candidate_state_match':am[sid]['state_match'],'delta':am[sid]['score_with_recorded_timeouts']-cm[sid]['score_with_recorded_timeouts']}
    if calls!='identical':
        row['arms']={}
        for name,p,t,m in [('control',a,at,cm[sid]),('step4',b,bt,am[sid])]:
            row['arms'][name]={'call_count':len(p['tool_calls']),'tool_names':[x['name'] for x in p['tool_calls']],'score':m['score_with_recorded_timeouts'],'call_f1_ignoring_state':m['call_f1_ignoring_state'],'matched_calls':m['matched_calls'],'stop_reason':t['stop_reason'],'elapsed_seconds':t['elapsed_seconds'],'last_budget_guard':next((x for x in reversed(t['trace']) if 'not_executed' in x),None)}
    rows.append(row)
out=Path('outputs/v11-r40-step4-trajectory-audit-01.json');assert not out.exists()
result={'time':timestamp(),'status':'complete','samples':150,'call_relations':dict(Counter(r['calls_relation'] for r in rows)),'generation_relations':dict(Counter(r['model_output_relation'] for r in rows)),'changed_state_hashes':sum(not r['state_hash_identical'] for r in rows),'state_fixed':sum(not r['control_state_match'] and r['candidate_state_match'] for r in rows),'state_regressed':sum(r['control_state_match'] and not r['candidate_state_match'] for r in rows),'changed_rows':[r for r in rows if r['calls_relation']!='identical'],'input_sha256':{str(p):digest(p) for p in [comparison,*paths,control_dir/'metrics.json',Path(__file__)]},'scope':'Completed step4/control150 only. Prefix-length differences ending at generation-budget guard do not establish learned tool/argument changes; no causal timing claim. State hash equality is distinct from correct-state indicator. Frozen score gate unchanged.'}
atomic_json(out,result)
print(json.dumps({k:result[k] for k in ['samples','call_relations','generation_relations','changed_state_hashes','state_fixed','state_regressed','changed_rows']},ensure_ascii=False))
