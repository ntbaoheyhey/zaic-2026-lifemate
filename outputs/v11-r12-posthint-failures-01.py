"""Read-only CPU audit of complete R3 output, with frozen exact-match categories."""
import argparse
import collections
import json
from pathlib import Path
from r11_rationalize import digest, summarize
from r11_audit_rationalization import read_rollouts
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp

p=argparse.ArgumentParser()
p.add_argument('--source',type=Path,required=True)
p.add_argument('--output',type=Path,required=True)
a=p.parse_args()
assert not a.output.exists() and not a.output.is_absolute()
report=json.loads((a.source/'report.json').read_text())
path=a.source/'rollouts.jsonl'
assert digest(path)==report['files_sha256'][str(path)]
rows=read_rollouts(path)
ids=sorted({r['id'] for r in rows})
measured=summarize(rows,ids)
assert all(report[k]==v for k,v in measured.items())
planpath=Path('outputs/v11-r3-pilot-plan-01.json')
plan=json.loads(planpath.read_text())
data=Path('data/train/train.jsonl')
assert digest(data)==plan['dataset_sha256'] and set(ids)<=set(plan['ids'])
gold={r['id']:r['label']['tool_calls'] for r in read_jsonl(data) if r['id'] in ids}
summary={}
details=[]
for arm,subset in [('greedy',[r for r in rows if r['trial']==0]),('hinted',[r for r in rows if r['trial']>0])]:
    counts=collections.Counter()
    for r in subset:
        m=r['metrics'];actual=r['prediction']['tool_calls'];expected=gold[r['id']]
        actual_names=collections.Counter(c['name'] for c in actual)
        expected_names=collections.Counter(c['name'] for c in expected)
        if m['score_with_recorded_timeouts']==1 and m['hash_valid'] and not m['schema_rejections']:
            bucket='full_success'
        elif m['execution_error'] or m['timed_out'] or not m['hash_valid'] or m['schema_rejections']:
            bucket='runtime_or_schema_invalid'
        elif expected and not actual:
            bucket='false_empty'
        elif actual_names!=expected_names:
            bucket='tool_name_multiset_mismatch'
        elif m['call_f1_ignoring_state']<1:
            bucket='same_tool_multiset_arguments_mismatch'
        elif not m['state_match']:
            bucket='call_f1_one_state_mismatch'
        else:
            bucket='other'
        counts[bucket]+=1
        details.append({'id':r['id'],'trial':r['trial'],'bucket':bucket,'stop_reason':m['stop_reason'],'score':m['score_with_recorded_timeouts'],'call_f1':m['call_f1_ignoring_state'],'state_match':m['state_match'],'predicted_calls':len(actual),'gold_calls':len(expected)})
    summary[arm]={'rollouts':len(subset),'counts':dict(counts)}
result={'time':timestamp(),'source':str(a.source),'samples':len(ids),'summary':summary,'details':details,'scope':'Observed disjoint failure categories,not causal isolation. Name multiset mismatch includes omission/repetition/read calls. Same names with lowF1 suggests argument discrepancy,not adjudicated semantics. No change to sampler,gate,model or recipe;full64 required.','input_sha256':{str(p):digest(p) for p in [path,a.source/'report.json',planpath,Path(__file__)]}}
atomic_json(a.output,result)
print(json.dumps(summary))
